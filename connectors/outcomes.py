"""Compare independent service records with operator-specified outcomes."""

import json
import os
import re

import httpx

from connectors.productivity import apis, metadata
from packages.core import Tool, patterns, register


def run_spec(value):
    repo, run, sha = value.split()
    if (
        repo not in os.getenv("VYOM_REPOS", "").split(",")
        or not re.fullmatch(r"[\w-]+/[\w.-]+", repo, re.ASCII)
        or repo.split("/")[1] in (".", "..")
        or not re.fullmatch("[1-9][0-9]{0,18}", run)
        or not re.fullmatch("[0-9a-f]{40}", sha)
    ):
        raise ValueError("Expected allowlisted repository, run ID and full SHA")
    return repo, run, sha


async def checkrun(value):
    repo, run, _ = run_spec(value)
    async with httpx.AsyncClient(
        timeout=10, trust_env=os.getenv("VYOM_TRUST_ENV") == "1", follow_redirects=False
    ) as client:
        url = f"https://api.github.com/repos/{repo}/actions/runs/{run}"
        async with client.stream("GET", url) as response:
            response.raise_for_status()
            buf = bytearray()
            async for chunk in response.aiter_bytes():
                buf.extend(chunk)
                if len(buf) > 200000:
                    raise ValueError("Run metadata too large")
    data = json.loads(buf)
    return json.dumps(
        {
            "repository": data["repository"]["full_name"],
            **{
                key: data[key]
                for key in (
                    "id",
                    "head_sha",
                    "status",
                    "conclusion",
                    "html_url",
                    "updated_at",
                )
            },
        }
    )


def verify_run(value, output):
    repo, run, sha = run_spec(value)
    record = json.loads(output)
    return (
        record["repository"] == repo
        and str(record["id"]) == run
        and record["head_sha"] == sha
        and record["status"] == "completed"
        and record["conclusion"] == "success"
        and record["html_url"] == f"https://github.com/{repo}/actions/runs/{run}"
    )


def record_spec(value):
    spec = json.loads(value)
    if set(spec) != {"service", "id", "expect"} or spec["service"] not in apis:
        raise ValueError("Expected service, id and expect")
    service, expected = spec["service"], spec["expect"]
    if (
        not isinstance(spec["id"], str)
        or not isinstance(expected, dict)
        or not expected
        or not set(expected) <= set(apis[service][1]["fields"].split(",")) - {"id"}
        or any(v in (None, "", [], {}) for v in expected.values())
    ):
        raise ValueError("Expected at least one nonempty supported field")
    return service, spec["id"], expected


async def checkrecord(value):
    service, identifier, _ = record_spec(value)
    return await metadata(service, identifier)


def verify_record(value, output):
    _, identifier, expected = record_spec(value)
    data = json.loads(output)
    return data["id"] == identifier and all(
        field in data
        and json.dumps(data[field], sort_keys=True) == json.dumps(want, sort_keys=True)
        for field, want in expected.items()
    )


if os.getenv("VYOM_REPOS"):
    register("checkrun", Tool(checkrun, verify_run, "network"))
    patterns["checkrun"] = "checkrun"

if any(
    os.getenv(f"VYOM_{s.upper()}_TOKEN") and os.getenv(f"VYOM_{s.upper()}_IDS")
    for s in apis
):
    register("checkrecord", Tool(checkrecord, verify_record, "network"))
    patterns["checkrecord"] = "checkrecord"
