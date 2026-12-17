import asyncio

import pytest

from packages.core import Graph, Tool, plan, tools
from packages.runtime import Store


def test_run():
    db = Store(":memory:")
    id = db.create("analysis", "b\na\nb", plan("deduplicate then sort and count"))
    asyncio.run(db.once())
    t = db.get(id)
    assert (
        t["state"] == "completed"
        and t["outputs"]["1"] == "a\nb"
        and '"words": 2' in t["outputs"]["2"]
    )


def test_graph():
    for node in [
        {"tool": "exec"},
        {"tool": "count", "needs": [0]},
        {"tool": "count", "needs": [-1]},
    ]:
        with pytest.raises(ValueError):
            Graph(steps=[node])


def test_recovery(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    db = Store(path)
    id = db.create("test", "cat", plan("count then checksum"))
    with db.db:
        db.transition(id, "running", "crash")
        db.db.execute("update tasks set outputs=?", ('{"0":"saved"}',))
    db.db.close()
    db = Store(path)
    asyncio.run(db.once())
    assert db.get(id)["outputs"]["0"] == "saved" and db.get(id)["state"] == "completed"


def test_failed_verification(monkeypatch):
    db = Store(":memory:")
    monkeypatch.setitem(tools, "count", Tool(tools["count"].run, lambda a, b: False))
    id = db.create("test", "x", plan("count"))
    asyncio.run(db.once())
    assert db.get(id)["state"] == "failed" and not db.get(id)["outputs"]


def test_model(monkeypatch):
    import json

    import httpx

    monkeypatch.setenv("VYOM_MODEL_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setenv("VYOM_MODEL", "test")
    seen = []

    async def post(self, url, **kw):
        seen.append(kw["json"])
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "choices": [{"message": {"content": '{"steps":[{"tool":"count"}]}'}}]
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    db = Store(":memory:")
    id = db.create("How many terms?", "private document", None)
    assert not asyncio.run(db.once()) and not seen
    db.control(id, "approve")
    asyncio.run(db.once())
    assert (
        db.get(id)["state"] == "approval"
        and len(seen) == 1
        and "private document" not in json.dumps(seen)
    )
    db.control(id, "approve")
    asyncio.run(db.once())
    assert db.get(id)["state"] == "completed" and len(seen) == 1


def test_retry_and_cancel(monkeypatch):
    db = Store(":memory:")
    original = tools["count"]
    calls = []

    async def run(s):
        calls.append(s)
        if len(calls) == 1:
            raise TimeoutError
        db.control(id, "cancel")
        return await original.run(s)

    monkeypatch.setitem(tools, "count", Tool(run, original.verify))
    id = db.create("count", "abc", plan("count"))
    asyncio.run(db.once())
    assert (
        len(calls) == 2
        and db.get(id)["state"] == "cancelled"
        and not db.get(id)["outputs"]
    )


def test_renew_consent(tmp_path):
    from packages import browser as browser

    path = tmp_path / "consent.db"
    db = Store(path)
    id = db.create("html", "<h1>test</h1>", plan("html"))
    db.control(id, "approve")
    db.db.close()
    db = Store(path)
    assert not asyncio.run(db.once()) and db.get(id)["state"] == "approval"


def test_concurrent_queue(tmp_path):
    db = Store(tmp_path / "stress.db")
    ids = [db.create("count", str(i), plan("count")) for i in range(100)]

    async def drain():
        while await db.once():
            pass

    async def run():
        await asyncio.gather(drain(), drain())

    asyncio.run(run())
    assert all(db.get(id)["state"] == "completed" for id in ids)
    assert (
        db.db.execute("select count(*) from events where message='Started'").fetchone()[
            0
        ]
        == 100
    )


def test_crash_after_checkpoint(tmp_path):
    import subprocess
    import sys

    path = tmp_path / "crash.db"
    child = """import asyncio,os,sys
from packages.core import tools,Tool,plan
from packages.runtime import Store
db=Store(sys.argv[1])
async def crash(data):os._exit(42)
tools['sort']=Tool(crash,lambda a,b:False)
db.create('recovery','b\\na\\nb',plan('deduplicate then sort'))
asyncio.run(db.once())
"""
    assert subprocess.run([sys.executable, "-c", child, str(path)]).returncode == 42
    db = Store(path)
    id = db.db.execute("select id from tasks").fetchone()[0]
    assert db.get(id)["outputs"] == {"0": "b\na"}
    asyncio.run(db.once())
    assert db.get(id)["outputs"] == {"0": "b\na", "1": "a\nb"}
    assert (
        db.db.execute(
            "select count(*) from events where message like '%deduplicate started'"
        ).fetchone()[0]
        == 1
    )


def test_schedule_priority_and_expiry(tmp_path):
    path = tmp_path / "repeat.db"
    db = Store(path)
    slow = db.create("count", "low", plan("count"))
    fast = db.create(
        "sort",
        "b\na",
        plan("sort"),
        priority=4,
        remaining=2,
        interval_s=60,
        retention=30,
    )
    asyncio.run(db.once())
    first = db.get(fast)
    assert first["state"] == "completed" and db.get(slow)["state"] == "queued"
    db.db.close()
    db = Store(path)
    successor = db.get(first["next_id"])
    assert successor["remaining"] == 1 and successor["due"] > first["expires"]
    asyncio.run(db.once())
    assert not asyncio.run(db.once())
    with db.db:
        db.db.execute("update tasks set due=0 where id=?", (successor["id"],))
        db.db.execute("update tasks set expires=1 where id=?", (fast,))
    db.purge()
    with pytest.raises(KeyError):
        db.get(fast)
    asyncio.run(db.once())
    assert (
        db.get(successor["id"])["state"] == "completed"
        and db.get(successor["id"])["next_id"] is None
    )


def test_review_survives_restart(tmp_path):
    path = tmp_path / "gate.db"
    db = Store(path)
    id = db.create("analysis", "a\na", plan("deduplicate then review then count"))
    asyncio.run(db.once())
    assert db.get(id)["outputs"] == {"0": "a"} and db.get(id)["state"] == "review"
    db.db.close()
    db = Store(path)
    assert not asyncio.run(db.once())
    db.control(id, "approve")
    asyncio.run(db.once())
    assert db.get(id)["state"] == "completed" and db.get(id)["outputs"]["1"] == "a"


def test_upgrade_v1(tmp_path):
    import sqlite3

    path = tmp_path / "old.db"
    with sqlite3.connect(path) as db:
        db.executescript("""
        CREATE TABLE tasks(id TEXT PRIMARY KEY,goal TEXT,source TEXT,graph TEXT,state TEXT,due REAL,created REAL,outputs TEXT DEFAULT '{}',epoch INTEGER DEFAULT 0);
        INSERT INTO tasks(id,goal,source,graph,state,due,created) VALUES('old','count','one two','{"steps":[{"tool":"count"}]}','queued',0,1);
        PRAGMA user_version=1;
        """)
    db = Store(path)
    assert db.db.execute("pragma user_version").fetchone()[0] == 2
    assert db.get("old")["mode"] == "balanced"
    asyncio.run(db.once())
    assert '"words": 2' in db.get("old")["outputs"]["0"]


def test_bounded_iteration_and_condition():
    graph = Graph(
        steps=[
            {"tool": "checksum", "each_line": True, "require_text": "red"},
            {"tool": "sort", "needs": [0]},
        ]
    )
    db = Store(":memory:")
    id = db.create("hash", "red\nblue", graph)
    asyncio.run(db.once())
    assert (
        db.get(id)["state"] == "completed"
        and len(db.get(id)["outputs"]["1"].splitlines()) == 2
    )
    blocked = db.create("hash", "blue", graph)
    asyncio.run(db.once())
    assert db.get(blocked)["state"] == "failed" and not db.get(blocked)["outputs"]
    with pytest.raises(ValueError):
        Graph(steps=[{"tool": "review", "each_line": True}])


def test_semantic_retrieval_and_erasure(monkeypatch):
    import httpx

    from packages.memory import semantic

    db = Store(":memory:")
    id = db.create("count fruit", "private contents", plan("count"))
    asyncio.run(db.once())
    seen = []

    async def post(self, url, **kwargs):
        assert url == "http://127.0.0.1:11434/api/embed"
        batch = kwargs["json"]["input"]
        seen.append(batch)
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"embeddings": [[0.1, 0.8] for _ in batch]},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    for _ in range(2):
        assert asyncio.run(semantic(db, "apples", "test"))[0]["id"] == id
    assert seen == [["apples", "count fruit count"], ["apples"]]
    with db.db:
        db.db.execute("delete from tasks")
    assert not db.db.execute("select * from vectors").fetchall()
