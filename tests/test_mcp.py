import json
import subprocess
import sys


def test_stdio():
    messages = [
        ("initialize", {}),
        ("tools/list", {}),
        ("tools/call", {"name": "sort", "arguments": {"text": "b\na"}}),
        ("tools/call", {"name": "file", "arguments": {"text": "secret"}}),
    ]
    data = "".join(
        json.dumps(dict(jsonrpc="2.0", id=i, method=m, params=p)) + "\n"
        for i, (m, p) in enumerate(messages)
    )
    result = subprocess.run(
        [sys.executable, "-m", "connectors.mcp"],
        input=data,
        capture_output=True,
        text=True,
        check=True,
        timeout=5,
    )
    init, listing, sort, blocked = map(json.loads, result.stdout.splitlines())
    assert init["result"]["serverInfo"]["name"] == "vyom"
    assert (
        len(listing["result"]["tools"]) == 7
        and sort["result"]["content"][0]["text"] == "a\nb"
    )
    assert blocked["error"]["code"] == -32602
