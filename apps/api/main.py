import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator

from apps.api.realtime import router as live_router
from connectors import outcomes as outcomes
from connectors import productivity as productivity
from connectors import research as research
from connectors import sources as sources
from packages import browser as browser
from packages import desktop as desktop
from packages.access import Access, disabled
from packages.core import Graph, plan, provider, tools
from packages.memory import recall, semantic
from packages.models import local
from packages.runtime import Store


@asynccontextmanager
async def lifespan(app):
    global store, workers
    provider()
    app.state.access = Access()
    store = Store(os.getenv("VYOM_DB", "vyom.db"))
    workers = [asyncio.create_task(store.worker()) for _ in range(2)]
    try:
        yield
    finally:
        for w in workers:
            w.cancel()
        await asyncio.gather(*workers, return_exceptions=True)
        store.db.close()


app = FastAPI(
    title="VYOM", version="0.2", lifespan=lifespan, docs_url=None, redoc_url=None
)


app.include_router(live_router)


@app.middleware("http")
async def guard(req: Request, call_next):
    host = req.headers.get("host", "")
    if host.split(":")[0] not in ("localhost", "127.0.0.1", "testserver"):
        return JSONResponse({"detail": "Local host required"}, 403)
    if req.url.path not in ("/health", "/ready"):
        role = app.state.access.identify(req.headers.get("authorization", ""))
        if not role:
            return JSONResponse(
                {"detail": "Authentication required"},
                401,
                headers={
                    "WWW-Authenticate": 'Basic realm="VYOM"',
                    "Cache-Control": "no-store",
                },
            )
        if role == "viewer" and req.method != "GET":
            return JSONResponse({"detail": "Read-only access"}, 403)
    if req.method != "GET":
        if (
            req.headers.get("x-vyom") != "1"
            or req.headers.get("origin", f"http://{host}") != f"http://{host}"
        ):
            return JSONResponse({"detail": "Same origin required"}, 403)
        length = req.headers.get("content-length", "")
        if (
            not length.isdigit()
            or int(length) > 600000
            or "transfer-encoding" in req.headers
        ):
            return JSONResponse({"detail": "Invalid request size"}, 413)
    response = await call_next(req)
    response.headers.update(
        {
            "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        }
    )
    return response


@app.exception_handler(RequestValidationError)
async def invalid(req, exc):
    return JSONResponse(
        {"detail": "Check field sizes, tool names and dependencies."}, 422
    )


class Task(BaseModel):
    model_config = ConfigDict(extra="forbid")
    goal: str = Field(min_length=1, max_length=500)
    source: str = Field(max_length=100000)
    graph: Graph | None = None
    mode: Literal["balanced", "fast", "local", "deep", "economy"] = "balanced"
    priority: int = Field(default=0, ge=-5, le=5)
    interval_s: int = Field(default=0, ge=0, le=2592000)
    runs: int = Field(default=1, ge=1, le=100)
    retention: int = Field(default=0, ge=0, le=31536000)

    @model_validator(mode="after")
    def bounds(self):
        if self.runs > 1 and self.interval_s < 60:
            raise ValueError("Minimum 60 seconds")
        return self

    due: float = Field(default=0, ge=0, le=4102444800)


def load(id):
    try:
        return store.get(id)
    except KeyError:
        raise HTTPException(404, "Unknown task")


@app.get("/health")
async def health():
    return {"alive": True}


@app.get("/ready")
async def ready():
    store.db.execute("select 1")
    if any(w.done() for w in workers):
        raise HTTPException(503, "Worker unavailable")
    return {"ready": True}


@app.get("/api/tasks")
async def tasks(request: Request):
    rows = store.db.execute(
        "select id,goal,created,due,state,priority,remaining from tasks order by created desc limit 200"
    )
    return dict(
        role=app.state.access.identify(request.headers.get("authorization", "")),
        tasks=[dict(r) for r in rows],
        stopped=store.stopped(),
        tools={
            k: {"permission": v.permission, "version": v.version}
            for k, v in tools.items()
            if not disabled(k)
        },
        model=urlsplit(provider()).hostname,
        embedding=os.getenv("VYOM_EMBED_MODEL"),
    )


@app.post("/api/plan")
async def preview(task: Task):
    try:
        graph = task.graph or plan(task.goal)
    except ValueError:
        raise HTTPException(422, "Plan exceeds graph limits")
    if task.mode == "local" and (
        (graph is None and not local())
        or (graph and any(tools[s.tool].permission == "network" for s in graph.steps))
    ):
        raise HTTPException(
            422, "Local mode requires a local planner and blocks network tools."
        )
    if graph is None and (task.mode == "fast" or not provider()):
        raise HTTPException(422, "Choose an operation or configure a planner.")
    return graph


@app.post("/api/tasks", status_code=201)
async def submit(task: Task):
    if store.stopped():
        raise HTTPException(409, "Emergency stop engaged")
    graph = await preview(task)
    return {
        "id": store.create(
            task.goal,
            task.source,
            graph,
            task.due,
            mode=task.mode,
            priority=task.priority,
            interval_s=task.interval_s,
            remaining=task.runs,
            retention=task.retention,
        )
    }


@app.get("/api/tasks/{id}")
async def detail(id: str):
    task = load(id)
    if task["state"] == "review":
        deps = task["graph"]["steps"][task["gate"]]["needs"]
        task["review_input"] = (
            "\n".join(task["outputs"][str(j)] for j in deps) if deps else task["source"]
        )
    task["events"] = [
        dict(r)
        for r in store.db.execute(
            "select at,message from events where task=? order by seq", (id,)
        )
    ]
    return task


@app.post("/api/tasks/{id}/{action}")
async def change(id: str, action: str):
    t = load(id)
    if action == "delete":
        if t["state"] not in ("completed", "failed", "cancelled"):
            raise HTTPException(409, "Cancel first")
        with store.db:
            store.db.execute("delete from tasks where id=?", (id,))
        return {"deleted": True}
    if store.stopped() and action != "cancel":
        raise HTTPException(409, "Emergency stop engaged")
    try:
        store.control(id, action)
    except ValueError:
        raise HTTPException(409, "Invalid transition")
    return load(id)["state"]


@app.post("/api/system/{action}")
async def system(action: str):
    if action not in ("stop", "start"):
        raise HTTPException(404)
    store.stop(action == "stop")
    return {"stopped": store.stopped()}


@app.get("/api/flows")
async def flows():
    return {
        r["name"]: json.loads(r["graph"])
        for r in store.db.execute("select * from flows order by name")
    }


@app.post("/api/flows")
async def save(name: str, graph: Graph):
    if not 0 < len(name.strip()) <= 80:
        raise HTTPException(422, "Name must be 1–80 characters")
    if store.db.execute("select 1 from flows where name=?", (name,)).fetchone():
        raise HTTPException(409, "Name exists")
    with store.db:
        store.db.execute(
            "insert into flows values(?,?)", (name, graph.model_dump_json())
        )
    return {"saved": True}


@app.post("/api/remove-flow")
async def remove(name: str):
    with store.db:
        store.db.execute("delete from flows where name=?", (name,))
    return {"deleted": True}


@app.get("/api/memory")
async def memory(q: str, tool: str | None = None):
    if not 1 <= len(q) <= 200:
        raise HTTPException(422, "Query must be 1–200 characters")
    return recall(store.db, q, tool)


@app.get("/metrics", response_class=PlainTextResponse)
async def metrics():
    lines = [
        f"vyom_{r['name']} {r['value']}"
        for r in store.db.execute("select * from metrics order by name")
    ]
    lines.extend(
        f'vyom_tasks{{state="{r["state"]}"}} {r["n"]}'
        for r in store.db.execute("select state,count(*) n from tasks group by state")
    )
    lines.append(f"vyom_stopped {int(store.stopped())}")
    return "\n".join(lines) + "\n"


class Delivery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=1, max_length=100)
    source: str = Field(max_length=100000)


@app.post("/api/events/{name}", status_code=201)
async def trigger(name: str, item: Delivery):
    """Only saved workflows can be explicitly triggered. Untrusted data is never a plan."""
    if store.stopped():
        raise HTTPException(409, "Emergency stop engaged")
    row = store.db.execute("select graph from flows where name=?", (name,)).fetchone()
    if not row:
        raise HTTPException(404, "Unknown workflow")
    import hashlib

    fingerprint = hashlib.sha256(item.token.encode()).hexdigest()
    seen = store.db.execute(
        "select task from deliveries where name=? and token=?", (name, fingerprint)
    ).fetchone()
    if seen:
        return {"id": seen[0], "duplicate": True}
    try:
        graph = Graph.model_validate_json(row[0])
    except ValueError:
        raise HTTPException(409, "Workflow needs an unavailable tool")
    with store.db:
        id = store.enqueue(name, item.source, graph)
        store.db.execute(
            "insert into deliveries values(?,?,?)", (name, fingerprint, id)
        )
    return {"id": id, "duplicate": False}


class Search(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    tool: str | None = None


@app.post("/api/memory/semantic")
async def ranked(search: Search):
    model = os.getenv("VYOM_EMBED_MODEL")
    if not model or store.stopped():
        raise HTTPException(409, "Local embedding search unavailable")
    try:
        return await semantic(store, search.query, model, search.tool)
    except (httpx.HTTPError, ValueError, TypeError, KeyError):
        raise HTTPException(502, "Check the local embedding model and its response")


app.mount("/", StaticFiles(directory=Path(__file__).parents[1] / "web", html=True))
