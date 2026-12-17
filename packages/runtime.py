import asyncio
import json
import sqlite3
import time
import uuid

import httpx

from .access import suspicious
from .core import Graph, propose, tools

schema = """
CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,goal TEXT,source TEXT,graph TEXT,state TEXT,due REAL,created REAL,outputs TEXT DEFAULT '{}',epoch INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY,task TEXT REFERENCES tasks ON DELETE CASCADE,at REAL,message TEXT);
CREATE TABLE IF NOT EXISTS flows(name TEXT PRIMARY KEY,graph TEXT);
CREATE INDEX IF NOT EXISTS event_task ON events(task,seq);
CREATE INDEX IF NOT EXISTS queue ON tasks(state,due,created);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value INTEGER);
INSERT OR IGNORE INTO settings VALUES('stop',0);
CREATE TABLE IF NOT EXISTS vectors(task TEXT REFERENCES tasks(id) ON DELETE CASCADE,model TEXT,embedding TEXT,PRIMARY KEY(task,model));
CREATE TABLE IF NOT EXISTS metrics(name TEXT PRIMARY KEY, value REAL NOT NULL);
CREATE TABLE IF NOT EXISTS deliveries(name TEXT, token TEXT, task TEXT, PRIMARY KEY(name,token));

"""


class ConditionFailed(Exception):
    pass


def joined(task, step):
    value = (
        "\n".join(task["outputs"][str(j)] for j in step.needs)
        if step.needs
        else task["source"]
    )
    if len(value) > 200000:
        raise ValueError("Input budget")
    if step.require_text is not None and step.require_text not in value:
        raise ConditionFailed()
    return value


async def transform(tool, value, each):
    if not each:
        out = await tool.run(value)
        if len(out) > 200000 or not tool.verify(value, out):
            raise ValueError("Verification failed")
        return out
    lines = value.splitlines()
    if not 1 <= len(lines) <= 500:
        raise ValueError("Iteration budget")
    parts = []
    size = 0
    for index, line in enumerate(lines):
        result = await transform(tool, line, False)
        size += len(result) + 1
        if size > 200001:
            raise ValueError("Output budget")
        parts.append(result)
        if index % 25 == 0:
            await asyncio.sleep(0)
    return "\n".join(parts)


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute("pragma foreign_keys=on")
        self.db.execute("pragma journal_mode=wal")
        if self.db.execute("pragma user_version").fetchone()[0] > 2:
            raise RuntimeError("Unknown schema")
        self.db.executescript(schema)
        if self.db.execute("pragma user_version").fetchone()[0] < 2:
            self.db.executescript("""
            BEGIN IMMEDIATE;
            ALTER TABLE tasks ADD priority INTEGER NOT NULL DEFAULT 0;
            ALTER TABLE tasks ADD interval_s INTEGER NOT NULL DEFAULT 0;
            ALTER TABLE tasks ADD remaining INTEGER NOT NULL DEFAULT 1;
            ALTER TABLE tasks ADD retention INTEGER NOT NULL DEFAULT 0;
            ALTER TABLE tasks ADD expires REAL;
            ALTER TABLE tasks ADD next_id TEXT;
            ALTER TABLE tasks ADD gate INTEGER;
            ALTER TABLE tasks ADD mode TEXT NOT NULL DEFAULT 'balanced';
            CREATE INDEX IF NOT EXISTS expiration ON tasks(expires);
            PRAGMA user_version=2;
            COMMIT;
            """)
        self.purge()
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

    def purge(self):
        with self.db:
            self.db.execute("delete from tasks where expires<=?", (time.time(),))

    def increment(self, name, delta=1):
        self.db.execute(
            "insert into metrics values(?,?) on conflict(name) do update set value=value+excluded.value",
            (name, delta),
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
        if state in ("completed", "failed", "cancelled"):
            self.db.execute(
                "update tasks set expires=case when retention>0 then ?+retention end where id=?",
                (time.time(), id),
            )
            self.increment(state + "_total")
        else:
            self.db.execute("update tasks set expires=null where id=?", (id,))
        self.event(id, msg)

    def create(self, goal, source, graph, due=0, **options):
        with self.db:
            return self.enqueue(goal, source, graph, due, **options)

    def enqueue(
        self,
        goal,
        source,
        graph,
        due=0,
        *,
        priority=0,
        interval_s=0,
        remaining=1,
        retention=0,
        mode="balanced",
    ):
        """Caller owns the transaction so creation and trigger acknowledgement are atomic."""
        id = uuid.uuid4().hex
        state = (
            "approval"
            if graph is None
            or any(tools[s.tool].permission != "compute" for s in graph.steps)
            else "queued"
        )
        self.db.execute(
            "insert into tasks(id,goal,source,graph,state,due,created,priority,interval_s,remaining,retention,mode) values(?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                id,
                goal,
                source,
                graph.model_dump_json() if graph else None,
                state,
                due,
                time.time(),
                priority,
                interval_s,
                remaining,
                retention,
                mode,
            ),
        )
        self.event(
            id, "Waiting for permission" if state == "approval" else "Plan queued"
        )
        if suspicious(source):
            self.event(id, "Warning · possible instructions in source treated as data")
        self.increment("created_total")
        return id

    def finish(self, task, graph):
        with self.db:
            self.transition(task["id"], "completed", "All steps verified")
            if task["remaining"] > 1:
                due = time.time() + task["interval_s"]
                successor = self.enqueue(
                    task["goal"],
                    task["source"],
                    graph,
                    due,
                    priority=task["priority"],
                    interval_s=task["interval_s"],
                    remaining=task["remaining"] - 1,
                    retention=task["retention"],
                    mode=task["mode"],
                )
                self.db.execute(
                    "update tasks set next_id=? where id=?", (successor, task["id"])
                )
                self.event(task["id"], "Next run scheduled")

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
        if state == "review" and action == "approve":
            task = self.get(id)
            index = task["gate"]
            node = task["graph"]["steps"][index]
            value = (
                "\n".join(task["outputs"][str(j)] for j in node["needs"])
                if node["needs"]
                else task["source"]
            )
            if len(value) > 200000:
                raise ValueError("Review size exceeded")
            task["outputs"][str(index)] = value
            with self.db:
                self.db.execute(
                    "update tasks set outputs=?,gate=null where id=?",
                    (json.dumps(task["outputs"]), id),
                )
                self.transition(
                    id,
                    "approval" if self.sensitive(task) else "queued",
                    f"Step {index + 1} approved",
                )
            return
        allowed = {
            "pause": (["running", "queued"], "paused"),
            "resume": (["paused"], "queued"),
            "approve": (["approval"], "queued"),
            "cancel": (
                ["approval", "paused", "queued", "running", "review"],
                "cancelled",
            ),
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
            "select id from tasks where state='queued' and due<=? order by priority desc,due,created limit 1",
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
                with self.db:
                    self.increment("model_calls_total")

                def record(tokens):
                    with self.db:
                        self.increment("reported_tokens_total", tokens)

                graph = await asyncio.wait_for(
                    propose(task["goal"], task["mode"], record), 25
                )
                if active():
                    with self.db:
                        self.db.execute(
                            "update tasks set graph=? where id=?",
                            (graph.model_dump_json(), id),
                        )
                        self.transition(id, "approval", "Review suggested operations")
                return True
            graph = Graph.model_validate(task["graph"])
            if task["mode"] == "local" and any(
                tools[s.tool].permission == "network" for s in graph.steps
            ):
                raise ValueError("Local mode blocks network tools")

            async def execute(i, s):
                tool = tools[s.tool]
                value = joined(task, s)
                start = time.monotonic()
                for attempt in range(3):
                    if not active():
                        return
                    try:
                        out = await asyncio.wait_for(
                            transform(tool, value, s.each_line), 15
                        )
                        break
                    except (TimeoutError, httpx.TransportError):
                        if not active():
                            return
                        if attempt == 2:
                            raise
                        with self.db:
                            self.increment("retries_total")
                            self.event(id, f"{i + 1} · retry {attempt + 1}")
                        await asyncio.sleep(0.2 * 2**attempt)
                if not active():
                    return
                outputs[str(i)] = out
                with self.db:
                    self.db.execute(
                        "update tasks set outputs=? where id=?",
                        (json.dumps(outputs), id),
                    )
                    if tool.permission in ("network", "files") and suspicious(out):
                        self.event(
                            id,
                            "Warning · possible instructions in tool output treated as data",
                        )
                    self.increment("verified_steps_total")
                    self.increment("tool_seconds_total", time.monotonic() - start)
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
                gate = next((i for i, s in batch if s.tool == "review"), None)
                if gate is not None:
                    node = graph.steps[gate]
                    joined(task, node)
                    with self.db:
                        self.db.execute(
                            "update tasks set gate=? where id=?", (gate, id)
                        )
                        self.transition(
                            id, "review", f"Review input to step {gate + 1}"
                        )
                    return True
                if not batch:
                    raise ValueError("Blocked graph")
                with self.db:
                    for i, s in batch:
                        self.event(id, f"{i + 1} · {s.tool} started")
                results = await asyncio.gather(
                    *(execute(i, s) for i, s in batch), return_exceptions=True
                )
                for (index, node), result in zip(batch, results):
                    if isinstance(result, BaseException):
                        if active():
                            with self.db:
                                self.event(
                                    id,
                                    f"{index + 1} · {node.tool} failed · {type(result).__name__}",
                                )
                        raise result
            if active():
                self.finish(task, graph)
        except Exception as exc:
            if active():
                with self.db:
                    self.transition(
                        id, "failed", f"Execution failed · {type(exc).__name__}"
                    )
        return True

    async def worker(self):
        cleanup = 0
        while True:
            if time.monotonic() >= cleanup:
                self.purge()
                cleanup = time.monotonic() + 10
            if not await self.once():
                await asyncio.sleep(0.15)
