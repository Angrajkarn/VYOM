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

    monkeypatch.setenv("AETHER_MODEL_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setenv("AETHER_MODEL", "test")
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
