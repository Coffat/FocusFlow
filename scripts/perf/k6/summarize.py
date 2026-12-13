"""Summarize a k6 CSV output (k6 run --out csv=...) into per-endpoint and per-load-stage stats.

Usage: python3 scripts/perf/k6/summarize.py artifacts/perf/stress.csv [--json out.json]
Only stdlib; percentiles use the nearest-rank method.
"""

from __future__ import annotations

import csv
import json
import math
import sys
from collections import defaultdict


def pct(values: list[float], p: float) -> float:
    if not values:
        return float("nan")
    s = sorted(values)
    k = max(0, math.ceil(p / 100 * len(s)) - 1)
    return s[k]


def main() -> None:
    path = sys.argv[1]
    out_json = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
    durations: list[tuple[int, str, float, bool]] = []
    vus: dict[int, float] = {}
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            ts = int(float(row["timestamp"]))
            metric = row["metric_name"]
            extra = row.get("extra_tags", "") or ""
            if metric == "vus":
                vus[ts] = float(row["metric_value"])
            elif metric == "http_req_duration" and "type=daily" in extra:
                durations.append(
                    (
                        ts,
                        row.get("name", ""),
                        float(row["metric_value"]),
                        row.get("status") == "200",
                    )
                )
    if not durations:
        sys.exit("no daily http_req_duration samples found")
    t0 = min(d[0] for d in durations)

    by_endpoint: dict[str, list[float]] = defaultdict(list)
    errors: dict[str, int] = defaultdict(int)
    for _, name, v, ok in durations:
        by_endpoint[name].append(v)
        errors[name] += 0 if ok else 1

    # bucket by observed VU level (rounded) to describe stress/spike stages
    def vu_at(ts: int) -> int:
        cands = [t for t in vus if t <= ts]
        return int(vus[max(cands)]) if cands else 0

    by_level: dict[int, list[float]] = defaultdict(list)
    err_level: dict[int, int] = defaultdict(int)
    for ts, _, v, ok in durations:
        level = vu_at(ts)
        by_level[level].append(v)
        err_level[level] += 0 if ok else 1

    result = {
        "endpoints": {
            n: {
                "count": len(v),
                "avg": sum(v) / len(v),
                "p50": pct(v, 50),
                "p95": pct(v, 95),
                "p99": pct(v, 99),
                "max": max(v),
                "errors": errors[n],
            }
            for n, v in sorted(by_endpoint.items())
        },
        "by_vus": {
            str(level): {
                "count": len(v),
                "p50": pct(v, 50),
                "p95": pct(v, 95),
                "p99": pct(v, 99),
                "error_rate": err_level[level] / len(v),
            }
            for level, v in sorted(by_level.items())
        },
        "duration_s": max(d[0] for d in durations) - t0,
    }
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if out_json:
        with open(out_json, "w") as fh:
            fh.write(text)
    print(text)


if __name__ == "__main__":
    main()
