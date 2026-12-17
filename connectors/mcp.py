"""Minimal stdio MCP tools server for verified pure VYOM transformations."""

import asyncio
import json
import sys

from packages.access import disabled
from packages.core import tools

names = ("count", "sort", "deduplicate", "links", "headings", "checksum", "keywords")
names = tuple(n for n in names if not disabled(n))
versions = ("2025-06-18", "2025-03-26", "2024-11-05")


def error(id, code, message):
    return {"jsonrpc": "2.0", "id": id, "error": {"code": code, "message": message}}


async def respond(msg):
    if (
        not isinstance(msg, dict)
        or msg.get("jsonrpc") != "2.0"
        or not isinstance(msg.get("method"), str)
    ):
        return error(None, -32600, "Invalid request")
    if "id" not in msg:
        return None
    id = msg["id"]
    method = msg["method"]
    params = msg.get("params", {})
    if not isinstance(params, dict):
        return error(id, -32602, "Invalid parameters")
    if method == "initialize":
        ver = params.get("protocolVersion")
        result = dict(
            protocolVersion=ver if ver in versions else versions[0],
            capabilities={"tools": {"listChanged": False}},
            serverInfo={"name": "vyom", "version": "0.2"},
        )
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        schema = {
            "type": "object",
            "properties": {"text": {"type": "string", "maxLength": 100000}},
            "required": ["text"],
            "additionalProperties": False,
        }
        result = {
            "tools": [
                dict(
                    name=name,
                    description=f"Run VYOM {name} on the supplied text",
                    inputSchema=schema,
                    annotations={"readOnlyHint": True, "openWorldHint": False},
                )
                for name in names
            ]
        }
    elif method == "tools/call":
        name = params.get("name")
        args = params.get("arguments")
        if (
            name not in names
            or not isinstance(args, dict)
            or set(args) != {"text"}
            or not isinstance(args["text"], str)
            or len(args["text"]) > 100000
        ):
            return error(id, -32602, "Invalid tool or input")
        tool = tools[name]
        text = args["text"]
        try:
            out = await tool.run(text)
            if len(out) > 200000 or not tool.verify(text, out):
                raise ValueError("Verification failed")
            result = {"content": [{"type": "text", "text": out}], "isError": False}
        except (ValueError, TypeError, UnicodeError):
            result = {
                "content": [{"type": "text", "text": "Transformation failed"}],
                "isError": True,
            }
    else:
        return error(id, -32601, "Unknown method")
    return {"jsonrpc": "2.0", "id": id, "result": result}


async def serve():
    while line := sys.stdin.buffer.readline(1000001):
        try:
            if len(line) > 1000000:
                while not line.endswith(b"\n") and line:
                    line = sys.stdin.buffer.readline(1000001)
                raise ValueError()
            reply = await respond(json.loads(line))
        except (ValueError, RecursionError):
            reply = error(None, -32700, "Parse error")
        if reply is not None:
            print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    asyncio.run(serve())
