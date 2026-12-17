import base64

import httpx
from fastapi.testclient import TestClient

from apps.api.main import app


def test_live_disabled(monkeypatch, tmp_path):
    monkeypatch.delenv("VYOM_REALTIME_KEY", raising=False)
    monkeypatch.setenv("VYOM_DB", str(tmp_path / "live.db"))
    with TestClient(app) as client:
        assert not client.get("/api/live").json()["enabled"]
        assert client.post("/api/live", headers={"x-vyom": "1"}).status_code == 503


def test_live_exchange(monkeypatch, tmp_path):
    monkeypatch.setenv("VYOM_DB", str(tmp_path / "live.db"))
    monkeypatch.setenv("VYOM_OPERATOR_TOKEN", "a" * 32)
    monkeypatch.setenv("VYOM_VIEWER_TOKEN", "b" * 32)
    monkeypatch.setenv("VYOM_REALTIME_KEY", "private-key")

    def auth(role, token):
        return "Basic " + base64.b64encode(f"{role}:{token * 32}".encode()).decode()

    async def exchange(self, url, headers, files):
        assert url == "https://api.openai.com/v1/realtime/calls"
        assert headers["Authorization"] == "Bearer private-key"
        assert b"m=audio " in files["sdp"][1]
        assert "gpt-realtime" in files["session"][1]
        return httpx.Response(201, content=b"v=0\r\nanswer")

    monkeypatch.setattr(httpx.AsyncClient, "post", exchange)
    with TestClient(
        app, headers={"x-vyom": "1", "content-type": "application/sdp"}
    ) as client:
        client.headers["Authorization"] = auth("viewer", "b")
        assert not client.get("/api/live").json()["enabled"]
        assert client.post("/api/live", content=b"v=0").status_code == 403
        client.headers["Authorization"] = auth("operator", "a")
        assert client.get("/api/live").json()["enabled"]
        assert client.post("/api/live", content=b"v=0\r\nm=video 1").status_code == 400
        result = client.post("/api/live", content=b"v=0\r\nm=audio 1")
        assert result.status_code == 200
        assert result.content == b"v=0\r\nanswer"
