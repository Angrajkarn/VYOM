"""Local retrieval over verified task summaries using word and character overlap."""

from collections import Counter
from math import sqrt

from .core import words


def features(s):
    text = " ".join(words(s))
    return Counter(text[i : i + 3] for i in range(len(text) - 2))


def recall(db, query, tool=None):
    terms = set(words(query))
    vector = features(query)
    results = []
    for row in db.execute(
        "select id,goal,graph,created from tasks where state='completed' order by created desc limit 1000"
    ):
        import json

        names = [s["tool"] for s in json.loads(row["graph"])["steps"]]
        if tool and tool not in names:
            continue
        value = row["goal"] + " " + " ".join(names)
        v = features(value)
        cosine = sum(n * v[k] for k, n in vector.items()) / max(
            1,
            sqrt(sum(x * x for x in v.values()) * sum(x * x for x in vector.values())),
        )
        score = (
            0.6 * len(terms.intersection(words(value))) / max(1, len(terms))
            + 0.4 * cosine
        )
        if score > 0:
            results.append(
                dict(id=row["id"], goal=row["goal"], score=round(score, 4), tools=names)
            )
    return sorted(results, key=lambda x: -x["score"])[:20]


def normalized(vector):
    from math import isfinite

    if (
        not isinstance(vector, list)
        or not 1 <= len(vector) <= 4096
        or not all(type(x) in (int, float) and abs(x) < 1e12 for x in vector)
    ):
        raise ValueError("Invalid embedding")
    norm = sqrt(sum(x * x for x in vector))
    if not norm or not isfinite(norm):
        raise ValueError("Empty vector")
    return [x / norm for x in vector]


async def semantic(store, query, model, tool=None):
    """Operator-requested local Ollama retrieval. Never include source or outputs."""
    import json

    import httpx

    rows = store.db.execute(
        """select t.id,t.goal,t.graph,v.embedding from tasks t
        left join vectors v on v.task=t.id and v.model=?
        where t.state='completed' order by t.created desc limit 100""",
        (model,),
    ).fetchall()
    names = {
        r["id"]: [s["tool"] for s in json.loads(r["graph"])["steps"]] for r in rows
    }
    rows = [r for r in rows if not tool or tool in names[r["id"]]]
    if not rows:
        return []
    missing = [r for r in rows if not r["embedding"]]
    values = [query] + [r["goal"] + " " + " ".join(names[r["id"]]) for r in missing]
    async with httpx.AsyncClient(trust_env=False, timeout=20) as client:
        response = await client.post(
            "http://127.0.0.1:11434/api/embed", json={"model": model, "input": values}
        )
        response.raise_for_status()
        vectors = [normalized(v) for v in response.json()["embeddings"]]
    if len(vectors) != len(values) or any(len(v) != len(vectors[0]) for v in vectors):
        raise ValueError("Inconsistent embeddings")
    if store.stopped():
        return []
    with store.db:
        for r, v in zip(missing, vectors[1:]):
            store.db.execute(
                "insert or replace into vectors select id,?,? from tasks where id=? and state='completed'",
                (model, json.dumps(v), r["id"]),
            )
    lexical = {r["id"]: r["score"] for r in recall(store.db, query, tool)}
    results = []
    for r in rows:
        cached = store.db.execute(
            "select embedding from vectors where task=? and model=?", (r["id"], model)
        ).fetchone()
        if not cached:
            continue
        vector = json.loads(cached[0])
        if len(vector) != len(vectors[0]):
            raise ValueError("Changed model dimensions")
        similarity = sum(x * y for x, y in zip(vector, vectors[0]))
        score = 0.7 * max(0, similarity) + 0.3 * lexical.get(r["id"], 0)
        if score > 0:
            results.append(
                dict(
                    id=r["id"],
                    goal=r["goal"],
                    score=round(score, 4),
                    tools=names[r["id"]],
                )
            )
    return sorted(results, key=lambda r: -r["score"])[:20]
