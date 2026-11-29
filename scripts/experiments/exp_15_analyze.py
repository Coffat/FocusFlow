"""Analyze exp_15 raw jsonl: means per condition + paired cluster-bootstrap CIs (cluster = persona)."""
from __future__ import annotations

import json
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path

RAW = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/experiments/exp_15_personalization_ablation_raw.jsonl")
OUT = RAW.with_name("exp_15_personalization_ablation_summary.json")
METRICS = ["j:overall", "j:preference_fit", "j:weakness_targeting", "j:time_fit",
           "d:pref_type_share", "d:weak_task_share", "d:frac_within15_opt", "d:outcome_coverage",
           "d:minutes_in_range", "schema_valid"]
CONDS = ["A_OFF", "E_PROFILE_ONLY", "B_SHIPPED", "C_FIXED", "D_UPPER"]
PAIRS = [("E_PROFILE_ONLY", "A_OFF"), ("B_SHIPPED", "A_OFF"), ("B_SHIPPED", "E_PROFILE_ONLY"),
         ("C_FIXED", "B_SHIPPED"), ("D_UPPER", "E_PROFILE_ONLY"), ("D_UPPER", "B_SHIPPED")]


def val(r, m):
    if m == "schema_valid":
        return float(r.get("schema_valid", False))
    k, n = m.split(":")
    src = r.get("judge" if k == "j" else "det") or {}
    return float(src[n]) if n in src else None


rows = [json.loads(l) for l in RAW.open()]
errs = [r for r in rows if "error" in r]
ok = [r for r in rows if "error" not in r and r.get("judge")]
# data[turn][cond][persona] -> list of per-metric dict
def agg(turn):
    d = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for r in ok:
        if turn in (None, r["turn"]):
            for m in METRICS:
                v = val(r, m)
                if v is not None:
                    d[r["cond"]][r["pid"]][m].append(v)
    return d


def persona_means(d, cond, m):
    return {p: statistics.fmean(v[m]) for p, v in d[cond].items() if m in v}


def boot(diffs, n=5000, seed=7):
    rng = random.Random(seed)
    ms = sorted(statistics.fmean(rng.choices(diffs, k=len(diffs))) for _ in range(n))
    return ms[int(.025 * n)], ms[int(.975 * n)]


result = {"n_rows": len(rows), "n_errors": len(errs), "errors_sample": [e["error"] for e in errs[:3]], "turns": {}}
for turn in (None, 1, 2):
    d = agg(turn)
    t = {"means": {}, "paired": {}}
    for c in CONDS:
        t["means"][c] = {m: round(statistics.fmean(persona_means(d, c, m).values()), 3)
                         for m in METRICS if persona_means(d, c, m)}
        t["means"][c]["n_obs"] = sum(len(v["j:overall"]) for v in d[c].values()) if d[c] else 0
    for a, b in PAIRS:
        pa = {m: persona_means(d, a, m) for m in METRICS}
        pb = {m: persona_means(d, b, m) for m in METRICS}
        t["paired"][f"{a}-{b}"] = {}
        for m in METRICS:
            common = [p for p in pa[m] if p in pb[m]]
            if len(common) < 2:
                continue
            diffs = [pa[m][p] - pb[m][p] for p in common]
            lo, hi = boot(diffs)
            t["paired"][f"{a}-{b}"][m] = {"mean_diff": round(statistics.fmean(diffs), 3),
                                          "ci95": [round(lo, 3), round(hi, 3)],
                                          "personas_pos": sum(x > 0 for x in diffs), "n_personas": len(diffs)}
    result["turns"]["all" if turn is None else f"turn{turn}"] = t
OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")


def fmt(t):
    lines = ["| cond | " + " | ".join(m.split(":")[-1] for m in METRICS[:8]) + " | n |", "|" + "---|" * 10]
    for c in CONDS:
        mm = t["means"][c]
        lines.append(f"| {c} | " + " | ".join(str(mm.get(m, "")) for m in METRICS[:8]) + f" | {mm['n_obs']} |")
    return "\n".join(lines)


for k, t in result["turns"].items():
    print(f"\n## {k}\n{fmt(t)}")
    for pair, ms in t["paired"].items():
        o = ms.get("j:overall")
        if o:
            print(f"  {pair}: overall diff {o['mean_diff']} CI{o['ci95']} personas+ {o['personas_pos']}/{o['n_personas']}")
print("errors:", len(errs), result["errors_sample"])
