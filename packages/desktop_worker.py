"""Internal worker started only inside a disposable Xvfb session."""

import base64
import hashlib
import json
import subprocess
import time
from pathlib import Path


def command(*args, data=None):
    return subprocess.run(
        args, input=data, check=True, capture_output=True, timeout=4
    ).stdout


def main():
    value = Path("input.txt").read_bytes()
    editor = subprocess.Popen(["mousepad", "--disable-server"])
    try:
        target = (
            command(
                "xdotool", "search", "--sync", "--onlyvisible", "--class", "^Mousepad$"
            )
            .splitlines()[0]
            .decode()
        )
        command(
            "xdotool",
            "windowfocus",
            "--sync",
            target,
            "windowsize",
            target,
            "840",
            "600",
            "mousemove",
            "--window",
            target,
            "100",
            "140",
            "click",
            "1",
        )
        clip = ["xclip", "-selection", "clipboard"]
        # Keep the owner alive until the editor retrieves the text.
        owner = subprocess.Popen(
            [*clip, "-quiet", "-in"],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            owner.stdin.write(value)
            owner.stdin.close()
            for _ in range(30):
                probe = subprocess.run([*clip, "-out"], capture_output=True, timeout=1)
                if probe.stdout == value:
                    break
                time.sleep(0.03)
            else:
                raise RuntimeError("Clipboard empty")
            command(
                "xdotool", "key", "ctrl+v", "sleep", "0.2", "key", "ctrl+a", "ctrl+c"
            )
            owner.wait(timeout=2)
            readback = command(*clip, "-out")
            if readback != value:
                raise RuntimeError("Editor mismatch")
            command(
                "xdotool", "key", "ctrl+Home", "mousemove", "920", "680", "sleep", "0.1"
            )
            image = command(
                "import", "-window", target, "-resize", "720x520>", "-strip", "png:-"
            )
            Path("result.json").write_text(
                json.dumps(
                    {
                        "sha256": hashlib.sha256(readback).hexdigest(),
                        "png": base64.b64encode(image).decode(),
                    }
                )
            )
        finally:
            if owner.poll() is None:
                owner.terminate()
            owner.wait(timeout=1)
    finally:
        editor.terminate()
        editor.wait(timeout=2)


if __name__ == "__main__":
    main()
