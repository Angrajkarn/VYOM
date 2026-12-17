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
