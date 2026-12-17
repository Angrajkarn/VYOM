"""Provider-specific request formats for schema-constrained planning."""

import os
import re
from urllib.parse import urlsplit

import httpx


def endpoint():
    url = os.getenv("VYOM_MODEL_URL", "").rstrip("/")
    if not url:
        return ""
    parsed = urlsplit(url)
    if (
        not parsed.hostname
        or parsed.username is not None
        or parsed.query
        or parsed.fragment
        or (
            parsed.scheme != "https"
            and not (
                parsed.hostname in {"127.0.0.1", "localhost"}
                and parsed.scheme == "http"
            )
        )
        or not os.getenv("VYOM_MODEL")
        or os.getenv("VYOM_PROVIDER", "openai")
        not in {"openai", "ollama", "anthropic", "gemini"}
    ):
        raise ValueError("Invalid model endpoint, model or provider")
    return url


def local():
    return urlsplit(endpoint()).hostname in {"127.0.0.1", "localhost"}


async def request(goal, prompt, mode):
    url = endpoint()
    if (
        not url
        or mode == "fast"
        or (mode == "local" and not local())
        or re.search(
            r"(?i)(bearer\s+|sk-[a-z0-9_-]{12,}|(?:password|api[_-]?key|secret)\s*[:=])",
            goal,
        )
    ):
        raise ValueError("Denied model request")
    kind = os.getenv("VYOM_PROVIDER", "openai")
    key = os.getenv("VYOM_MODEL_KEY")
    model = os.environ["VYOM_MODEL"]
    if mode in ("deep", "economy"):
        model = os.getenv("VYOM_MODEL_" + mode.upper(), model)
    budget = {"economy": 256, "deep": 1536}.get(mode, 512)
    headers = {}
    messages = [dict(role="system", content=prompt), dict(role="user", content=goal)]
    if kind == "anthropic":
        path = "/messages"
        headers["anthropic-version"] = "2023-06-01"
        if key:
            headers["x-api-key"] = key
        body = dict(
            model=model, system=prompt, messages=messages[1:], max_tokens=budget
        )
    elif kind == "gemini":
        if not re.fullmatch("[A-Za-z0-9_.-]+", model):
            raise ValueError("Invalid model identifier")
        path = f"/models/{model}:generateContent"
        if key:
            headers["x-goog-api-key"] = key
        body = dict(
            systemInstruction={"parts": [{"text": prompt}]},
            contents=[{"role": "user", "parts": [{"text": goal}]}],
            generationConfig={
                "maxOutputTokens": budget,
                "responseMimeType": "application/json",
            },
        )
    else:
        if key:
            headers["Authorization"] = "Bearer " + key
        if kind == "ollama":
            path = "/api/chat"
            body = dict(
                model=model,
                messages=messages,
                format="json",
                stream=False,
                options={"num_predict": budget},
            )
        else:
            path = "/chat/completions"
            body = dict(model=model, messages=messages, max_tokens=budget)
    async with httpx.AsyncClient(
        trust_env=False, timeout=20, follow_redirects=False
    ) as client:
        response = await client.post(url + path, headers=headers, json=body)
        response.raise_for_status()
        if len(response.content) > 200000:
            raise ValueError("Model response too large")
        data = response.json()
    usage = data.get("usage", {})
    if kind == "ollama":
        return data["message"]["content"], data.get("prompt_eval_count", 0) + data.get(
            "eval_count", 0
        )
    if kind == "anthropic":
        return data["content"][0]["text"], usage.get("input_tokens", 0) + usage.get(
            "output_tokens", 0
        )
    if kind == "gemini":
        return data["candidates"][0]["content"]["parts"][0]["text"], data.get(
            "usageMetadata", {}
        ).get("totalTokenCount", 0)
    return data["choices"][0]["message"]["content"], usage.get("total_tokens", 0)
