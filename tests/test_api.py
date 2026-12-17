import time

import pytest
from fastapi.testclient import TestClient

from apps.api.main import app


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("AETHER_DB", str(tmp_path / "a.db"))
    with TestClient(app, headers={"x-aether": "1"}) as c:
        yield c


def test_api(client):
    assert client.get("/ready").status_code == 200
    body = {"goal": "deduplicate then count", "source": "red\nred"}
    assert (
        client.post(
            "/api/tasks", json=body, headers={"origin": "https://invalid.org"}
        ).status_code
        == 403
    )
    url = "/api/tasks/" + client.post("/api/tasks", json=body).json()["id"]
    for _ in range(40):
        t = client.get(url).json()
        if t["state"] == "completed":
            break
        time.sleep(0.02)
    assert '"words": 1' in t["outputs"]["1"]
    assert client.post(url + "/cancel").status_code == 409
    assert (
        client.post(url + "/delete").is_success and client.get(url).status_code == 404
    )


def test_approval(client):
    url = (
        "/api/tasks/"
        + client.post(
            "/api/tasks",
            json={"goal": "html", "source": "<h1>hello</h1>", "due": time.time() + 60},
        ).json()["id"]
    )
    assert client.get(url).json()["state"] == "approval"
    assert client.post(url + "/approve").json() == "queued"
    assert client.post("/api/system/stop").is_success
    assert client.get(url).json()["state"] == "paused"
    assert client.post(url + "/resume").status_code == 409
    assert client.post(url + "/cancel").is_success


def test_flows(client):
    assert client.post(
        "/api/flows?name=a", json={"steps": [{"tool": "count"}]}
    ).is_success
    assert "a" in client.get("/api/flows").json()
    assert client.post("/api/remove-flow?name=a").is_success
    assert not client.get("/api/flows").json()


def test_memory(client):
    url = (
        "/api/tasks/"
        + client.post(
            "/api/tasks", json={"goal": "count apples", "source": "private"}
        ).json()["id"]
    )
    for _ in range(40):
        if client.get(url).json()["state"] == "completed":
            break
        time.sleep(0.02)
    assert client.get("/api/memory?q=apples").json()[0]["goal"] == "count apples"
    assert not client.get("/api/memory?q=private").json()
    client.post(url + "/delete")
    assert not client.get("/api/memory?q=apples").json()


def test_denies_unknown_graph(client):
    body = {"goal": "test", "source": "secret", "graph": {"steps": [{"tool": "shell"}]}}
    response = client.post("/api/tasks", json=body)
    assert response.status_code == 422 and "secret" not in response.text
    assert client.post("/api/system/stop", headers={"x-aether": "0"}).status_code == 403
