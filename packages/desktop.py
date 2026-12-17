"""One isolated Linux desktop per approved document preview."""

import asyncio
import base64
import hashlib
import json
import os
import shutil
import signal
import sys
import tempfile
from pathlib import Path

from .core import Tool, patterns, register

required = (
    "xvfb-run",
    "Xvfb",
    "xauth",
    "dbus-run-session",
    "mousepad",
    "xdotool",
    "xclip",
    "import",
)


async def render(value):
    if not value.strip() or len(value) > 8000 or "\x00" in value:
        raise ValueError("Invalid desktop text")
    with tempfile.TemporaryDirectory() as home:
        path = Path(home)
        (path / "input.txt").write_text(value)
        env = {
            "HOME": home,
            "PATH": os.environ["PATH"],
            "LANG": "C.UTF-8",
            "NO_AT_BRIDGE": "1",
            "GSETTINGS_BACKEND": "memory",
        }
        if "LD_LIBRARY_PATH" in os.environ:
            env["LD_LIBRARY_PATH"] = os.environ["LD_LIBRARY_PATH"]
        proc = await asyncio.create_subprocess_exec(
            "xvfb-run",
            "-a",
            "-s",
            "-screen 0 960x720x24 -nolisten tcp",
            "dbus-run-session",
            "--",
            sys.executable,
            "-I",
            str(Path(__file__).with_name("desktop_worker.py").resolve()),
            cwd=home,
            env=env,
            start_new_session=True,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            if await proc.wait():
                raise RuntimeError("Desktop interaction failed")
        finally:
            if proc.returncode is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                await proc.wait()
        return (path / "result.json").read_text()


def verify(value, out):
    result = json.loads(out)
    image = base64.b64decode(result["png"], validate=True)
    return (
        image.startswith(b"\x89PNG\r\n\x1a\n")
        and image.endswith(b"IEND\xaeB`\x82")
        and result["sha256"] == hashlib.sha256(value.encode()).hexdigest()
    )


if os.environ.get("VYOM_DESKTOP") == "1":
    if any(not shutil.which(tool) for tool in required):
        raise RuntimeError("Missing desktop dependencies")
    register("desktop", Tool(render, verify, "desktop"))
    patterns["desktop"] = "desktop|mousepad"
