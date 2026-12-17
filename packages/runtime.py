import asyncio
import json
import sqlite3
import time
import uuid

import httpx

from .core import Graph, propose, tools

schema = """
CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,goal TEXT,source TEXT,graph TEXT,state TEXT,due REAL,created REAL,outputs TEXT DEFAULT '{}',epoch INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY,task TEXT REFERENCES tasks ON DELETE CASCADE,at REAL,message TEXT);
CREATE TABLE IF NOT EXISTS flows(name TEXT PRIMARY KEY,graph TEXT);
CREATE INDEX IF NOT EXISTS event_task ON events(task,seq);
CREATE INDEX IF NOT EXISTS queue ON tasks(state,due,created);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value INTEGER);
INSERT OR IGNORE INTO settings VALUES('stop',0);
PRAGMA user_version=1;
"""


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("pragma foreign_keys=on")
        self.db.execute("pragma journal_mode=wal")
        if self.db.execute("pragma user_version").fetchone()[0] > 1:
            raise RuntimeError("Unknown schema")
        self.db.executescript(schema)
        with self.db:
            for row in self.db.execute(
                "select id,state,graph from tasks where state in ('running','queued','paused')"
            ).fetchall():
                if self.sensitive(row):
                    self.transition(
                        row["id"], "approval", "Renew permission after restart"
                    )
                elif row["state"] == "running":
                    self.transition(row["id"], "queued", "Recovered checkpoint")

    def sensitive(self, row):
        graph = row["graph"]
        if isinstance(graph, str):
            graph = json.loads(graph)
        return not graph or any(
            s["tool"] not in tools or tools[s["tool"]].permission != "compute"
            for s in graph["steps"]
        )

    def stopped(self):
        return bool(
            self.db.execute("select value from settings where key='stop'").fetchone()[0]
        )

    def event(self, id, msg):
        self.db.execute(
            "insert into events(task,at,message) values(?,?,?)", (id, time.time(), msg)
        )

    def transition(self, id, state, msg):
        self.db.execute(
            "update tasks set state=?,epoch=epoch+1 where id=?", (state, id)
        )
        self.event(id, msg)

    def create(self, goal, source, graph, due=0):
        id = uuid.uuid4().hex
        state = (
            "approval"
            if graph is None
            or any(tools[s.tool].permission != "compute" for s in graph.steps)
            else "queued"
        )
        with self.db:
            self.db.execute(
                "insert into tasks(id,goal,source,graph,state,due,created) values(?,?,?,?,?,?,?)",
                (
                    id,
                    goal,
                    source,
                    graph.model_dump_json() if graph else None,
                    state,
                    due,
                    time.time(),
                ),
            )
            self.event(
                id, "Waiting for permission" if state == "approval" else "Plan queued"
            )
        return id

    def get(self, id):
        row = self.db.execute("select * from tasks where id=?", (id,)).fetchone()
        if not row:
            raise KeyError(id)
        task = dict(row)
        task["graph"] = json.loads(task["graph"] or "null")
        task["outputs"] = json.loads(task["outputs"])
        return task

    def control(self, id, action):
        state = self.get(id)["state"]
        allowed = {
            "pause": (["running", "queued"], "paused"),
            "resume": (["paused"], "queued"),
            "approve": (["approval"], "queued"),
            "cancel": (["approval", "paused", "queued", "running"], "cancelled"),
            "retry": (
                ["failed"],
                "approval" if self.sensitive(self.get(id)) else "queued",
            ),
        }
        if action not in allowed or state not in allowed[action][0]:
            raise ValueError("Invalid transition")
        with self.db:
            self.transition(id, allowed[action][1], action.capitalize())

    def stop(self, value):
        with self.db:
            self.db.execute("update settings set value=? where key='stop'", (value,))
            if value:
                for row in self.db.execute(
                    "select id from tasks where state in ('queued','running')"
                ).fetchall():
                    self.transition(
                        row["id"],
                        "paused" if self.get(row["id"])["graph"] else "approval",
                        "Emergency stop",
                    )

    def current(self, id, epoch):
        row = self.db.execute(
            "select state,epoch from tasks where id=?", (id,)
        ).fetchone()
        return row and tuple(row) == ("running", epoch)

    async def once(self):
        if self.stopped():
            return False
        row = self.db.execute(
            "select id from tasks where state='queued' and due<=? order by due,created limit 1",
            (time.time(),),
        ).fetchone()
        if not row:
            return False
        id = row["id"]
        with self.db:
            self.transition(id, "running", "Started")
        task = self.get(id)
        epoch = task["epoch"]

        def active():
            return self.current(id, epoch)

        outputs = task["outputs"]
        try:
            if not task["graph"]:
                graph = await asyncio.wait_for(propose(task["goal"]), 25)
                if active():
                    with self.db:
                        self.db.execute(
                            "update tasks set graph=? where id=?",
                            (graph.model_dump_json(), id),
                        )
                        self.transition(id, "approval", "Review suggested operations")
                return True
            graph = Graph.model_validate(task["graph"])

            async def execute(i, s):
                tool = tools[s.tool]
                value = (
                    "\n".join(outputs[str(j)] for j in s.needs)
                    if s.needs
                    else task["source"]
                )
                if len(value) > 200000:
                    raise ValueError("Input budget")
                start = time.monotonic()
                for attempt in range(3):
                    if not active():
                        return
                    try:
                        out = await asyncio.wait_for(tool.run(value), 15)
                        break
                    except (TimeoutError, httpx.TransportError):
                        if attempt == 2:
                            raise
                        with self.db:
                            self.event(id, f"{i + 1} · retry {attempt + 1}")
                        await asyncio.sleep(0.2 * 2**attempt)
                if not active():
                    return
                if len(out) > 200000 or not tool.verify(value, out):
                    raise ValueError("Verification failed")
                outputs[str(i)] = out
                with self.db:
                    self.db.execute(
                        "update tasks set outputs=? where id=?",
                        (json.dumps(outputs), id),
                    )
                    self.event(
                        id,
                        f"{i + 1} · {s.tool} verified in {(time.monotonic() - start) * 1000:.2f} ms",
                    )

            while active() and len(outputs) < len(graph.steps):
                batch = [
                    (i, s)
                    for i, s in enumerate(graph.steps)
                    if str(i) not in outputs and all(str(j) in outputs for j in s.needs)
                ]
                if not batch:
                    raise ValueError("Blocked graph")
                with self.db:
                    for i, s in batch:
                        self.event(id, f"{i + 1} · {s.tool} started")
                results = await asyncio.gather(
                    *(execute(i, s) for i, s in batch), return_exceptions=True
                )
                for result in results:
                    if isinstance(result, BaseException):
                        raise result
            if active():
                with self.db:
                    self.transition(id, "completed", "All steps verified")
        except Exception as exc:
            if active():
                with self.db:
                    self.transition(
                        id, "failed", f"Execution failed · {type(exc).__name__}"
                    )
        return True

    async def worker(self):
        while True:
            if not await self.once():
                await asyncio.sleep(0.15)
