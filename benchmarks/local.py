"""Run using python -m benchmarks.local."""

import asyncio
import json
import math
import platform
import resource
import statistics
import tempfile
import time
from pathlib import Path

from packages.core import plan
from packages.runtime import Store


async def benchmark(n=100):
    with tempfile.TemporaryDirectory() as d:
        db = Store(Path(d) / "bench.db")
        goal = "deduplicate then sort and count"
        source = "beta\nalpha\nbeta\n" * 100
        timings = []
        passed = 0
        cpu = time.process_time()
        start = time.perf_counter()
        for _ in range(n):
            before = time.perf_counter()
            id = db.create(goal, source, plan(goal))
            await db.once()
            task = db.get(id)
            timings.append((time.perf_counter() - before) * 1000)
            passed += int(
                task["state"] == "completed"
                and task["outputs"]["1"] == "alpha\nbeta"
                and json.loads(task["outputs"]["2"])["words"] == 2
            )
        duration = time.perf_counter() - start
        print(
            json.dumps(
                dict(
                    platform=platform.platform(),
                    python=platform.python_version(),
                    workload="300 lines, deduplicate then sort and count, sequential SQLite WAL",
                    tasks=n,
                    verified=passed,
                    p50_ms=round(statistics.median(timings), 3),
                    p95_ms=round(sorted(timings)[math.ceil(0.95 * n) - 1], 3),
                    tasks_per_second=round(n / duration, 2),
                    cpu_seconds=round(time.process_time() - cpu, 3),
                    process_maxrss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                ),
                indent=2,
            )
        )
        db.db.close()
        if passed != n:
            raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(benchmark())
