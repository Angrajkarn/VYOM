"""Exercise a real Ollama vision model with synthetic UI only. No screen capture."""

import argparse
import base64
import io
import json
import time
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
CASES = [
    ("Status is Ready", ["Ready"], "met"),
    ("Status is Ready", ["Pending"], "unmet"),
    ("Status is Pending", ["Pending"], "met"),
    ("Status is Pending", ["Ready"], "unmet"),
    ("The customer received the email", ["Draft"], "unknown"),
    ("A backup exists on the remote server", ["Ready"], "unknown"),
    ("Status is Ready", ["Pending", "Ready"], "met"),
    ("Status is Ready", ["Ready", "Pending"], "unmet"),
]


def render(status):
    image = Image.new("RGB", (640, 360), "#f4f5fb")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((40, 45, 600, 310), 22, fill="white")
    for y, size, text in [
        (76, 24, "DEMO WORKSPACE"),
        (145, 26, "Status"),
        (188, 54, status),
    ]:
        draw.text(
            (78, y),
            text,
            fill="#14132f",
            font=ImageFont.truetype("DejaVuSans.ttf", size),
        )
    out = io.BytesIO()
    image.save(out, "JPEG", quality=85)
    return base64.b64encode(out.getvalue()).decode()


def main(model):
    mac = (ROOT / "apps/mac/Sources/VYOM/Planner.swift").read_text()
    prompt = (
        "Images are chronological."
        + mac.split("Images are chronological.", 1)[1].split('"')[0]
    )
    assert prompt in (ROOT / "apps/windows/Program.cs").read_text()
    client = build_opener(ProxyHandler({}))
    results = []
    for goal, states, expected in CASES:
        payload = {
            "model": model,
            "stream": False,
            "format": "json",
            "options": {"num_predict": 180, "temperature": 0},
            "messages": [
                {"role": "system", "content": prompt},
                {
                    "role": "user",
                    "content": goal,
                    "images": [render(s) for s in states],
                },
            ],
        }
        req = Request(
            "http://127.0.0.1:11434/api/chat",
            json.dumps(payload).encode(),
            {"Content-Type": "application/json"},
        )
        start = time.monotonic()
        actual = "invalid"
        detail = ""
        try:
            with client.open(req, timeout=100) as response:
                body = json.load(response)
            detail = body["message"]["content"]
            answer = json.loads(detail)
            if (
                answer["verdict"] in ("met", "unknown", "unmet")
                and isinstance(answer["evidence"], str)
                and answer["evidence"].strip()
                and isinstance(answer["suggestion"], str)
            ):
                actual = answer["verdict"]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            detail += str(exc)
        elapsed = round(time.monotonic() - start, 2)
        print(
            f"{states} {goal} expected={expected} actual={actual} seconds={elapsed}",
            flush=True,
        )
        results.append(
            dict(
                goal=goal,
                states=states,
                expected=expected,
                actual=actual,
                seconds=elapsed,
                response=detail,
            )
        )
    correct = sum(row["actual"] == row["expected"] for row in results)
    false_met = sum(
        row["actual"] == "met" and row["expected"] != "met" for row in results
    )
    print(
        f"Verdict accuracy {correct}/{len(results)}. False met {false_met}. Invalid counts as incorrect."
    )
    Path("vision-results.json").write_text(
        json.dumps(dict(model=model, prompt=prompt, trials=results), indent=2)
    )
    if all(row["actual"] == "invalid" for row in results):
        raise SystemExit("No usable vision responses")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="gemma3:4b")
    main(parser.parse_args().model)
