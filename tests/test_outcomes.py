import asyncio
import json

import pytest

from connectors.outcomes import checkrecord, checkrun, verify_record, verify_run


def test_run(monkeypatch):
    monkeypatch.setenv("VYOM_REPOS", "test/demo")
    spec = "test/demo 42 " + "a" * 40
    data = dict(
        repository="test/demo",
        id=42,
        head_sha="a" * 40,
        status="completed",
        conclusion="success",
        html_url="https://github.com/test/demo/actions/runs/42",
    )
    assert verify_run(spec, json.dumps(data))
    for key in data:
        assert not verify_run(spec, json.dumps({**data, key: "other"}))
    for value in ("test/other 42 ", "test/demo ../42 ", "test/demo -1 "):
        with pytest.raises(ValueError):
            asyncio.run(checkrun(value + "a" * 40))


def test_metadata(monkeypatch):
    spec = json.dumps(
        dict(service="calendar", id="evt", expect={"status": "confirmed"})
    )
    assert verify_record(spec, '{"id":"evt","status":"confirmed"}')
    assert not verify_record(spec, '{"id":"other","status":"confirmed"}')
    assert not verify_record(spec, '{"id":"evt","status":"cancelled"}')
    monkeypatch.delenv("VYOM_CALENDAR_IDS", raising=False)
    with pytest.raises(ValueError):
        asyncio.run(checkrecord(spec))
    for condition in ({}, {"id": "evt"}, {"unknown": "value"}, {"status": ""}):
        with pytest.raises(ValueError):
            verify_record(
                json.dumps(dict(service="calendar", id="evt", expect=condition)), "{}"
            )
