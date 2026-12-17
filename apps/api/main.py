import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from connectors import sources as sources
from packages import browser as browser
from packages.core import Graph, plan, provider, tools
from packages.memory import recall
from packages.runtime import Store


@asynccontextmanager
async def lifespan(app):
    global store, workers
    provider()
    store = Store(os.getenv("AETHER_DB", "aether.db"))
    workers = [asyncio.create_task(store.worker()) for _ in range(2)]
    try:
        yield
    finally:
        for w in workers:
            w.cancel()
        await asyncio.gather(*workers, return_exceptions=True)
        store.db.close()


app = FastAPI(
    title="AETHER", version="0.1", lifespan=lifespan, docs_url=None, redoc_url=None
)


@app.middleware("http")
async def guard(req: Request, call_next):
    host = req.headers.get("host", "")
    if host.split(":")[0] not in ("localhost", "127.0.0.1", "testserver"):
        return JSONResponse({"detail": "Local host required"}, 403)
    if req.method != "GET":
        if (
            req.headers.get("x-aether") != "1"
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
            "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'",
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
async def tasks():
    rows = store.db.execute(
        "select id,goal,created,due,state from tasks order by created desc limit 200"
    )
    return dict(
        tasks=[dict(r) for r in rows],
        stopped=store.stopped(),
        tools={
            k: {"permission": v.permission, "version": v.version}
            for k, v in tools.items()
        },
        model=urlsplit(provider()).hostname,
    )


@app.post("/api/plan")
async def preview(task: Task):
    try:
        graph = task.graph or plan(task.goal)
    except ValueError:
        raise HTTPException(422, "Plan exceeds graph limits")
    if graph is None and not provider():
        raise HTTPException(422, "Choose an operation or configure a planner.")
    return graph


@app.post("/api/tasks", status_code=201)
async def submit(task: Task):
    if store.stopped():
        raise HTTPException(409, "Emergency stop engaged")
    graph = await preview(task)
    return {"id": store.create(task.goal, task.source, graph, task.due)}


@app.get("/api/tasks/{id}")
async def detail(id: str):
    task = load(id)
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
        r["name"]: Graph.model_validate_json(r["graph"])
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


app.mount("/", StaticFiles(directory=Path(__file__).parents[1] / "web", html=True))
