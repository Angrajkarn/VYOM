"""Metadata-only Google APIs and a read-only SQLite catalog."""

import asyncio
import json
import os
import re
import sqlite3
from functools import partial
from pathlib import Path

import httpx

from packages.core import Tool, patterns, register

# API endpoints and projections are trusted code. Inputs may only name an approved record.
apis = {
    "gmail": (
        "https://gmail.googleapis.com/gmail/v1/users/me/messages/",
        {"format": "metadata", "fields": "id,threadId,labelIds,internalDate"},
    ),
    "drive": (
        "https://www.googleapis.com/drive/v3/files/",
        {"fields": "id,name,mimeType,modifiedTime,size"},
    ),
    "calendar": (
        "https://www.googleapis.com/calendar/v3/calendars/primary/events/",
        {"fields": "id,status,summary,start,end"},
    ),
}


async def metadata(kind, identifier):
    if not re.fullmatch(
        "[a-zA-Z0-9_-]{1,256}", identifier
    ) or identifier not in os.getenv(f"VYOM_{kind.upper()}_IDS", "").split(","):
        raise ValueError("Unknown record")
    token = os.environ[f"VYOM_{kind.upper()}_TOKEN"]
    prefix, params = apis[kind]
    async with httpx.AsyncClient(
        trust_env=False, timeout=8, follow_redirects=False
    ) as client:
        response = await client.get(
            prefix + identifier,
            params=params,
            headers={"Authorization": "Bearer " + token},
        )
        response.raise_for_status()
        data = response.json()
        result = json.dumps(
            {k: data[k] for k in params["fields"].split(",") if k in data},
            ensure_ascii=False,
        )
        if token in result:
            raise ValueError("Reflected credential")
        return result


def verify_metadata(identifier, out):
    data = json.loads(out)
    return data.get("id") == identifier and len(data) > 1


def catalog(alias):
    sources = json.loads(os.environ["VYOM_DATABASES"])
    path = Path(sources[alias]).resolve(strict=True)
    if not path.is_file():
        raise ValueError("Invalid database")
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        rows = db.execute(
            "select name,type from sqlite_schema where type in ('view','table') and name not like 'sqlite_%' order by name limit 500"
        )
        return json.dumps([{"name": name, "type": kind} for name, kind in rows])
    finally:
        db.close()


async def database(alias):
    return await asyncio.to_thread(catalog, alias)


def verify_catalog(alias, out):
    return alias in json.loads(os.environ["VYOM_DATABASES"]) and all(
        row["name"] and row["type"] in ("table", "view") for row in json.loads(out)
    )


for service in apis:
    if os.getenv(f"VYOM_{service.upper()}_TOKEN") and os.getenv(
        f"VYOM_{service.upper()}_IDS"
    ):
        if not os.getenv("VYOM_OPERATOR_TOKEN"):
            raise RuntimeError(
                "Configure operator access before enabling Google connectors"
            )
        register(service, Tool(partial(metadata, service), verify_metadata, "network"))
        patterns[service] = service

if os.getenv("VYOM_DATABASES"):
    register("database", Tool(database, verify_catalog, "files"))
    patterns["database"] = "database|sqlite"
