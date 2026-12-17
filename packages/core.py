import collections
import hashlib
import json
import os
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    tool: str
    needs: list[int] = Field(default_factory=list, max_length=8)


class Graph(BaseModel):
    model_config = ConfigDict(extra="forbid")
    steps: list[Step] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def check(self):
        for i, s in enumerate(self.steps):
            if (
                s.tool not in tools
                or len(set(s.needs)) != len(s.needs)
                or any(j < 0 or j >= i for j in s.needs)
            ):
                raise ValueError("Invalid operation or dependency")
            if tools[s.tool].permission in ("files", "network") and s.needs:
                raise ValueError("Source tools must be roots")
        return self


@dataclass(frozen=True)
class Tool:
    run: Callable[[str], Awaitable[str]]
    verify: Callable[[str, str], bool]
    permission: str = "compute"
    version: str = "1.0"


tools: dict[str, Tool] = {}


def register(name, tool):
    if name in tools or tool.permission not in (
        "compute",
        "browser",
        "files",
        "network",
    ):
        raise ValueError("Invalid manifest")
    tools[name] = tool


def pure(name, func, verify):
    async def invoke(value):
        return func(value)

    register(name, Tool(invoke, verify))


def words(s):
    return re.findall(r"\w+(?:['’-]\w+)*", s.casefold())


def stats(s):
    return json.dumps(
        dict(words=len(words(s)), lines=len(s.splitlines()), characters=len(s)),
        indent=2,
    )


def check_stats(s, out):
    return json.loads(out) == {
        "words": sum(1 for _ in words(s)),
        "characters": len(s),
        "lines": len(s.splitlines()),
    }


pure("count", stats, check_stats)
pure(
    "deduplicate",
    lambda s: "\n".join(dict.fromkeys(s.splitlines())),
    lambda s, o: list(dict.fromkeys(s.splitlines())) == o.split("\n") if s else o == "",
)
pure(
    "sort",
    lambda s: "\n".join(sorted(s.splitlines())),
    lambda s, o: o == "\n".join(sorted(s.splitlines())),
)
pure(
    "keywords",
    lambda s: json.dumps(
        collections.Counter(words(s)).most_common(10), ensure_ascii=False
    ),
    lambda s, o: (
        json.loads(o)
        == [list(p) for p in collections.Counter(words(s)).most_common(10)]
    ),
)
pure(
    "checksum",
    lambda s: hashlib.sha256(s.encode()).hexdigest(),
    lambda s, o: hashlib.new("sha256", s.encode()).hexdigest() == o,
)


def links(s):
    return list(dict.fromkeys(re.findall(r'https?://[^\s<>"\x27]+', s)))


pure("links", lambda s: "\n".join(links(s)), lambda s, o: o.splitlines() == links(s))


def headings(s):
    return [
        line.lstrip("# ").strip()
        for line in s.splitlines()
        if re.match(r"^#{1,6}\s+\S", line)
    ]


pure(
    "headings",
    lambda s: "\n".join(headings(s)),
    lambda s, o: o.splitlines() == headings(s),
)

patterns = {
    "deduplicate": r"dedup\w*|unique|remove duplicates",
    "sort": r"sort\w*|alphabetize",
    "count": r"count\w*|statistics|stats",
    "keywords": r"keywords?|frequen\w*|top words",
    "links": r"links?|urls?",
    "headings": r"headings?|outline",
    "checksum": r"hash|checksum|sha256",
}


def plan(goal):
    nodes = []
    parents = []
    for part in re.split(r"\bthen\b|→", goal.lower()):
        hits = []
        for name, pattern in patterns.items():
            m = re.search(r"\b(?:" + pattern + r")\b", part)
            if m:
                hits.append((m.start(), name))
        if not hits:
            return None
        start = len(nodes)
        nodes.extend(Step(tool=name, needs=parents) for _, name in sorted(hits))
        parents = list(range(start, len(nodes)))
    return Graph(steps=nodes)


def provider():
    url = os.getenv("AETHER_MODEL_URL", "").rstrip("/")
    if url:
        parsed = urlsplit(url)
        local = parsed.hostname in ("localhost", "127.0.0.1")
        if (
            not parsed.hostname
            or parsed.username is not None
            or parsed.query
            or parsed.fragment
            or (parsed.scheme != "https" and not (local and parsed.scheme == "http"))
            or not os.getenv("AETHER_MODEL")
        ):
            raise ValueError(
                "Configure an HTTPS or local model endpoint and model name"
            )
    return url


async def propose(goal):
    url = provider()
    if not url or re.search(
        r"(?i)(bearer\s+|sk-[a-z0-9_-]{12,}|(?:password|api[_-]?key|secret)\s*[:=])",
        goal,
    ):
        raise ValueError("Unsafe endpoint")
    available = [k for k, v in tools.items() if v.permission == "compute"]
    prompt = (
        'Return only JSON {"steps":[{"tool":"count","needs":[]}]}. Choose only '
        + ",".join(available)
        + ". needs lists earlier zero-based indices. Empty needs reads source. If impossible return {}."
    )
    headers = {}
    if key := os.getenv("AETHER_MODEL_KEY"):
        headers["Authorization"] = "Bearer " + key
    async with httpx.AsyncClient(trust_env=False, timeout=20) as client:
        res = await client.post(
            url + "/chat/completions",
            headers=headers,
            json={
                "model": os.environ["AETHER_MODEL"],
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": goal},
                ],
                "max_tokens": 512,
            },
        )
        res.raise_for_status()
        graph = Graph.model_validate_json(
            res.json()["choices"][0]["message"]["content"]
        )
        if any(s.tool not in available for s in graph.steps):
            raise ValueError("Disallowed model tool")
        return graph
