"""Score matched, externally observed end-to-end trials without replacing failures."""

import csv
import json
import math
import statistics
import sys
from collections import defaultdict

systems = ("VYOM", "Skydive")


def compare(records):
    groups = defaultdict(dict)
    for row in records:
        key = tuple(row[k].strip() for k in ("machine", "mode", "task", "trial"))
        tool = row["system"]
        ms = float(row["elapsed_ms"])
        if (
            not all(key)
            or tool not in systems
            or tool in groups[key]
            or row["verified"] not in ("yes", "no")
            or not math.isfinite(ms)
            or ms <= 0
        ):
            raise ValueError("Invalid or duplicated observation")
        groups[key][tool] = (ms, row["verified"] == "yes")
    if not groups or any(set(pair) != set(systems) for pair in groups.values()):
        raise ValueError("Each trial needs one observation per system")
    reports = []
    for machine, mode, task in sorted({key[:3] for key in groups}):
        pairs = [v for k, v in groups.items() if k[:3] == (machine, mode, task)]
        report = dict(machine=machine, mode=mode, task=task, attempts_each=len(pairs))
        both = [pair for pair in pairs if all(obs[1] for obs in pair.values())]
        report["jointly_verified"] = len(both)
        for system in systems:
            latencies = sorted(pair[system][0] for pair in both)
            report[system] = {
                "verified": sum(pair[system][1] for pair in pairs),
                "matched_median_ms": statistics.median(latencies) if both else None,
                "matched_p95_ms": latencies[math.ceil(len(both) * 0.95) - 1]
                if both
                else None,
            }
        if both:
            report["skydive_over_vyom_median"] = (
                report["Skydive"]["matched_median_ms"]
                / report["VYOM"]["matched_median_ms"]
            )
        reports.append(report)
    return reports


if __name__ == "__main__":
    with open(sys.argv[1], newline="", encoding="utf-8") as data:
        print(json.dumps(compare(csv.DictReader(data)), indent=2))
