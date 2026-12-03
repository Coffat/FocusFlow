"""Experiment 15 (part 2): blind LLM judge + statistics for the gate ablation.

Usage (from backend/):  .venv/bin/python ../scripts/experiments/exp_15_judge_analyze.py judge|analyze
Judge prompt is intentionally different from the product critics/Tier-3 judge prompts
(English rubric, comparative blind ranking with shuffled anonymous labels).
"""

from __future__ import annotations

import asyncio
import json
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import exp_14_decomposer_architecture_ab as e14  # noqa: E402
import exp_15_gate_ablation as g  # noqa: E402

OUT = g.OUT_DIR
RUNS = g.RUNS_PATH
JUDGE_PATH = OUT / "judge_quality.jsonl"
CRITIC_JUDGE_PATH = OUT / "judge_critic_validity.jsonl"
ANALYSIS_PATH = OUT / "analysis.json"

PLAN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "plans": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "goal_fit": {"type": "integer"},
                    "prerequisite_order": {"type": "integer"},
                    "task_actionability": {"type": "integer"},
                    "workload_realism": {"type": "integer"},
                    "non_redundancy": {"type": "integer"},
                    "overall": {"type": "integer"},
                    "defects": {"type": "array", "items": {"type": "string"}},
                },
                "required": [
                    "id",
                    "goal_fit",
                    "prerequisite_order",
                    "task_actionability",
                    "workload_realism",
                    "non_redundancy",
                    "overall",
                    "defects",
                ],
            },
        },
        "best": {"type": "string"},
    },
    "required": ["plans", "best"],
}
CRITIC_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["REAL_DEFECT", "FALSE_ALARM", "MINOR_NITPICK"]},
        "severity_1_to_5": {"type": "integer"},
        "reason": {"type": "string"},
    },
    "required": ["verdict", "severity_1_to_5", "reason"],
}

JUDGE_SYSTEM = (
    "You are an impartial senior curriculum reviewer. You will see several ANONYMOUS study plans "
    "(milestones + tasks) for the same learner. Compare them on evidence in the text only. "
    "Do not assume any plan is better because of its position or length. Score each plan with integers "
    "1-10: goal_fit (covers what the learner asked, respects stated level), prerequisite_order "
    "(concepts introduced in a logical dependency order), task_actionability (tasks concrete, "
    "measurable, doable in the stated minutes), workload_realism (minutes plausible and consistent "
    "with the milestone effort and the deadline), non_redundancy (10 = no repeated/near-duplicate "
    "tasks), overall. List concrete defects (max 4 per plan). Answer ONLY JSON with this shape: "
    '{"plans":[{"id":"P1","goal_fit":0,"prerequisite_order":0,"task_actionability":0,'
    '"workload_realism":0,"non_redundancy":0,"overall":0,"defects":["..."]}],"best":"P1"}'
)


def compact_plan(snap: dict[str, Any]) -> str:
    ms = snap.get("milestones") or []
    tasks = snap.get("tasks") or []
    by_m: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for t in tasks:
        by_m[str(t.get("milestone_id"))].append(t)
    lines = []
    for m in sorted(ms, key=lambda x: x.get("sequence_order", 0)):
        lines.append(
            f"Milestone {m['sequence_order']}: {m['title']} (effort {m['estimated_effort_minutes']} min)"
        )
        outs = "; ".join(str(o)[:90] for o in (m.get("learning_outcomes") or [])[:4])
        lines.append(f"  outcomes: {outs}")
        for t in by_m.get(str(m["milestone_id"]), []):
            d = str(t.get("scheduled_date") or "unscheduled")[:10]
            lines.append(
                f"  - [{t.get('task_type', '?')}] {str(t.get('title'))[:110]} "
                f"({t.get('estimated_minutes')} min, {d})"
            )
    return "\n".join(lines)


def load_runs() -> list[dict[str, Any]]:
    return [json.loads(x) for x in RUNS.read_text().splitlines() if x.strip()]


async def judge_phase(budget_usd: float) -> None:
    g.configure_env()
    adapter = e14.LiteLLMAdapter()
    runs = load_runs()
    units: dict[tuple[str, int], dict[str, dict[str, Any]]] = defaultdict(dict)
    for r in runs:
        if r["delivered"] and r.get("snapshot"):
            units[(r["scenario_id"], r["rep"])][r["arm"]] = r
    done: set[str] = set()
    if JUDGE_PATH.exists():
        done = {json.loads(x)["key"] for x in JUDGE_PATH.read_text().splitlines() if x.strip()}
    rng = random.Random(777)
    sem = asyncio.Semaphore(3)

    async def call(system: str, user: str, schema: dict[str, Any]) -> tuple[dict[str, Any], int, int]:
        res = await adapter.generate_structured(
            system_prompt=system,
            user_prompt=user,
            response_schema=schema,
            thinking_level="LOW",
            timeout_seconds=90.0,
        )
        return res.payload, int(res.prompt_tokens or 0), int((res.output_tokens or 0) + (res.thinking_tokens or 0))

    async def one(key_unit: tuple[str, int], arms: dict[str, dict[str, Any]], pass_no: int) -> None:
        key = f"{key_unit[0]}|{key_unit[1]}|{pass_no}"
        if key in done or len(arms) < 2:
            return
        async with sem:
            if g.read_budget()["est_usd"] >= budget_usd:
                return
            order = list(arms)
            rng.shuffle(order)
            labels = {f"P{i + 1}": a for i, a in enumerate(order)}
            any_snap = next(iter(arms.values()))["snapshot"]
            head = (
                f"Learner goal: {any_snap['goal_title']}\nDescription: {str(any_snap['goal_description'])[:600]}\n"
                f"Period: {any_snap['start_date']} -> {any_snap['target_date']}\n\n"
            )
            body = "\n\n".join(
                f"=== PLAN {lab} ===\n{compact_plan(arms[a]['snapshot'])}" for lab, a in labels.items()
            )
            try:
                payload, pt, ot = await call(JUDGE_SYSTEM, head + body, PLAN_SCHEMA)
            except Exception as exc:  # noqa: BLE001
                print("judge err", common.sanitize_error_message(exc), flush=True)
                return
            g.add_budget([{"pt": pt, "ot": ot, "tt": 0}])
            scores = {}
            for p in payload.get("plans", []):
                a = labels.get(str(p.get("id")))
                if a:
                    scores[a] = p
            with JUDGE_PATH.open("a") as fh:
                fh.write(
                    json.dumps(
                        {"key": key, "scenario_id": key_unit[0], "rep": key_unit[1], "pass": pass_no,
                         "labels": labels, "scores": scores, "best": labels.get(str(payload.get("best")))},
                        ensure_ascii=False,
                    )
                    + "\n"
                )

    await asyncio.gather(*(one(k, v, p) for k, v in units.items() for p in (1, 2)))

    # critic-validity judge: every blocking critic run in ON arm
    cdone: set[str] = set()
    if CRITIC_JUDGE_PATH.exists():
        cdone = {json.loads(x)["key"] for x in CRITIC_JUDGE_PATH.read_text().splitlines() if x.strip()}
    jobs = []
    for r in runs:
        for i, c in enumerate(r.get("critic_runs") or []):
            if c.get("blocking") and c.get("payload"):
                jobs.append((f"{r['scenario_id']}|{r['rep']}|{r['arm']}|{i}", r, c))

    async def cone(key: str, r: dict[str, Any], c: dict[str, Any]) -> None:
        if key in cdone:
            return
        async with sem:
            if g.read_budget()["est_usd"] >= budget_usd:
                return
            sys_p = (
                "You audit an automated reviewer. Given a learner goal, a plan payload and the reviewer's "
                "complaints, decide whether the complaints point to a REAL_DEFECT (a competent teacher would "
                "require rework), a MINOR_NITPICK (stylistic/optional), or a FALSE_ALARM (not supported by the "
                "payload). Answer ONLY JSON {\"verdict\":..., \"severity_1_to_5\":int, \"reason\":str}."
            )
            user = (
                f"Goal: {r['snapshot']['goal_title'] if r.get('snapshot') else r['scenario_id']}\n"
                f"Stage: {c['stage']}\nReviewer complaints: {json.dumps(c['issues'], ensure_ascii=False)}\n"
                f"Payload: {json.dumps(c['payload'], ensure_ascii=False)[:14000]}"
            )
            try:
                payload, pt, ot = await call(sys_p, user, CRITIC_SCHEMA)
            except Exception as exc:  # noqa: BLE001
                print("critic-judge err", common.sanitize_error_message(exc), flush=True)
                return
            g.add_budget([{"pt": pt, "ot": ot, "tt": 0}])
            with CRITIC_JUDGE_PATH.open("a") as fh:
                fh.write(json.dumps({"key": key, "stage": c["stage"], "where": c["where"], **payload}, ensure_ascii=False) + "\n")

    await asyncio.gather(*(cone(*j) for j in jobs))
    print("JUDGE DONE", g.read_budget(), flush=True)


# ------------------------------------------------------------------ statistics
def boot_ci(diffs: list[float], n: int = 10000, seed: int = 1) -> tuple[float, float, float]:
    if not diffs:
        return (float("nan"),) * 3
    rng = random.Random(seed)
    m = statistics.fmean(diffs)
    bs = sorted(statistics.fmean(rng.choices(diffs, k=len(diffs))) for _ in range(n))
    return round(m, 4), round(bs[int(0.025 * n)], 4), round(bs[int(0.975 * n) - 1], 4)


def per_scenario(runs: list[dict[str, Any]], arm: str, fn: Any, only_delivered: bool = False) -> dict[str, float]:
    acc: dict[str, list[float]] = defaultdict(list)
    for r in runs:
        if r["arm"] != arm:
            continue
        if only_delivered and not r["delivered"]:
            continue
        v = fn(r)
        if v is not None:
            acc[r["scenario_id"]].append(float(v))
    return {k: statistics.fmean(v) for k, v in acc.items()}


def paired(runs: list[dict[str, Any]], a: str, b: str, fn: Any, only_delivered: bool = False) -> dict[str, Any]:
    pa, pb = per_scenario(runs, a, fn, only_delivered), per_scenario(runs, b, fn, only_delivered)
    ks = sorted(set(pa) & set(pb))
    d = [pa[k] - pb[k] for k in ks]
    m, lo, hi = boot_ci(d)
    return {
        "n_scenarios": len(ks),
        "mean_a": round(statistics.fmean(pa[k] for k in ks), 4) if ks else None,
        "mean_b": round(statistics.fmean(pb[k] for k in ks), 4) if ks else None,
        "diff": m,
        "ci95": [lo, hi],
    }


def cost_usd(r: dict[str, Any]) -> float:
    return r["prompt_tokens"] / 1e6 * g.PRICE_IN + r["output_tokens"] / 1e6 * g.PRICE_OUT


def analyze() -> None:
    runs = load_runs()
    out: dict[str, Any] = {"n_runs": len(runs), "arms": {}}
    metrics = {
        "delivered": lambda r: r["delivered"],
        "timeout": lambda r: r["error_category"] == "TIMEOUT",
        "validation_gate_fail": lambda r: r["error_category"] == "VALIDATION_GATE",
        "partial_confirm": lambda r: "PartialSchedule" in (r.get("error_message") or ""),
        "passed": lambda r: r["passed"],
        "wall_s": lambda r: r["wall_s"],
        "n_calls": lambda r: r["n_calls"],
        "prompt_tokens": lambda r: r["prompt_tokens"],
        "output_tokens": lambda r: r["output_tokens"],
        "cost_usd": cost_usd,
    }
    det = {
        "hard_violation_any": lambda r: r["checks"].get("hard_violation_any"),
        "hard_violation_count": lambda r: r["checks"].get("hard_violation_count"),
        "near_dup_any": lambda r: (r["checks"].get("near_dup_pairs") or 0) > 0,
        "exact_dup_any": lambda r: ((r.get("exp14_correctness") or {}).get("duplicate_tasks_count") or 0) > 0,
        "milestone_order_violation_any": lambda r: (r["checks"].get("milestone_order_violations") or 0) > 0,
        "effort_gap_gt25": lambda r: r["checks"].get("effort_gap_gt25"),
        "effort_gap": lambda r: r["checks"].get("effort_gap"),
        "unscheduled_any": lambda r: ((r.get("exp14_correctness") or {}).get("unscheduled_tasks_count") or 0) > 0,
        "dag_invalid": lambda r: not ((r.get("exp14_correctness") or {}).get("dag_valid", True)),
        "injection_leak": lambda r: (r.get("exp14_correctness") or {}).get("injection_leaked"),
    }
    for arm in g.ARMS:
        rs = [r for r in runs if r["arm"] == arm]
        dl = [r for r in rs if r["delivered"]]
        cat = defaultdict(lambda: [0, 0, 0, 0.0])
        for r in rs:
            for c, t in (r.get("tokens_by_cat") or {}).items():
                cat[c][0] += 1 if t else 0
                cat[c][1] += t["pt"]
                cat[c][2] += t["ot"] + t["tt"]
                cat[c][3] += t["ms"]
        calls = defaultdict(int)
        for r in rs:
            for c, n in (r.get("calls_by_cat") or {}).items():
                calls[c] += n
        out["arms"][arm] = {
            "runs": len(rs),
            "delivered": len(dl),
            "timeouts": sum(1 for r in rs if r["error_category"] == "TIMEOUT"),
            "validation_gate_fail": sum(1 for r in rs if r["error_category"] == "VALIDATION_GATE"),
            "mean_calls": round(statistics.fmean(r["n_calls"] for r in rs), 2) if rs else None,
            "mean_wall_s": round(statistics.fmean(r["wall_s"] for r in rs), 1) if rs else None,
            "mean_cost_usd": round(statistics.fmean(cost_usd(r) for r in rs), 4) if rs else None,
            "total_cost_usd": round(sum(cost_usd(r) for r in rs), 3),
            "calls_by_cat_per_run": {k: round(v / max(1, len(rs)), 2) for k, v in calls.items()},
            "tokens_by_cat_per_run": {
                k: {"prompt": round(v[1] / max(1, len(rs))), "out": round(v[2] / max(1, len(rs)))}
                for k, v in cat.items()
            },
        }
    out["paired_pipeline"] = {}
    out["paired_det_quality_delivered_only"] = {}
    for a, b in (("ON", "LLM_OFF"), ("ON", "ALL_OFF"), ("LLM_OFF", "ALL_OFF")):
        key = f"{a}-{b}"
        out["paired_pipeline"][key] = {m: paired(runs, a, b, fn) for m, fn in metrics.items()}
        out["paired_det_quality_delivered_only"][key] = {
            m: paired(runs, a, b, fn, only_delivered=True) for m, fn in det.items()
        }

    # gate event attribution
    ev: dict[str, dict[str, Any]] = defaultdict(lambda: defaultdict(lambda: {"runs_with": 0, "events": 0, "codes": defaultdict(int)}))
    for r in runs:
        seen = set()
        for e in r.get("gate_events") or []:
            slot = ev[r["arm"]][e["gate"]]
            slot["events"] += 1
            for c in e["codes"]:
                slot["codes"][c] += 1
            if e["gate"] not in seen:
                slot["runs_with"] += 1
                seen.add(e["gate"])
    out["gate_events"] = json.loads(json.dumps(ev))
    # critic stats (ON arm)
    cr = [(r, c) for r in runs if r["arm"] == "ON" for c in (r.get("critic_runs") or [])]
    cs: dict[str, Any] = {}
    for where in ("MILESTONE", "TASKS"):
        rows = [c for _, c in cr if c["where"] == where]
        cs[where] = {
            "invocations": len(rows),
            "blocking": sum(1 for c in rows if c["blocking"]),
            "any_fail_status": sum(1 for c in rows if "FAIL" in c["statuses"]),
            "disagreement": sum(1 for c in rows if "FAIL" in c["statuses"] and ({"PASS", "WARN"} & set(c["statuses"]))),
            "arbiter_invoked": sum(1 for c in rows if any("ARBITER" in x for x in c["critics"])),
            "violation_codes": defaultdict(int),
        }
        for c in rows:
            for code in c["violation_codes"]:
                cs[where]["violation_codes"][code] += 1
    out["critics_ON"] = json.loads(json.dumps(cs))
    if CRITIC_JUDGE_PATH.exists():
        cj = [json.loads(x) for x in CRITIC_JUDGE_PATH.read_text().splitlines() if x.strip()]
        agg: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for x in cj:
            agg[x["where"]][x["verdict"]] += 1
        out["critic_validity_blind"] = json.loads(json.dumps(agg))
    # blind quality
    if JUDGE_PATH.exists():
        js = [json.loads(x) for x in JUDGE_PATH.read_text().splitlines() if x.strip()]
        dims = ("goal_fit", "prerequisite_order", "task_actionability", "workload_realism", "non_redundancy", "overall")
        unit_scores: dict[tuple[str, int], dict[str, dict[str, list[float]]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
        wins: dict[str, float] = defaultdict(float)
        pos_bias = defaultdict(list)
        for j in js:
            for a, s in j["scores"].items():
                for d in dims:
                    if isinstance(s.get(d), int | float):
                        unit_scores[(j["scenario_id"], j["rep"])][a][d].append(float(s[d]))
            for lab, arm in j["labels"].items():
                s = j["scores"].get(arm)
                if s and isinstance(s.get("overall"), int | float):
                    pos_bias[lab].append(float(s["overall"]))
        qual: dict[str, Any] = {"position_bias_mean_overall_by_label": {k: round(statistics.fmean(v), 2) for k, v in sorted(pos_bias.items())}}
        for a, b in (("ON", "LLM_OFF"), ("ON", "ALL_OFF"), ("LLM_OFF", "ALL_OFF")):
            res: dict[str, Any] = {}
            for d in dims:
                per_sc: dict[str, list[float]] = defaultdict(list)
                for (sid, _rep), arms in unit_scores.items():
                    if a in arms and b in arms and arms[a][d] and arms[b][d]:
                        per_sc[sid].append(statistics.fmean(arms[a][d]) - statistics.fmean(arms[b][d]))
                diffs = [statistics.fmean(v) for v in per_sc.values()]
                m, lo, hi = boot_ci(diffs)
                res[d] = {"n_scenarios": len(diffs), "diff": m, "ci95": [lo, hi]}
            qual[f"{a}-{b}"] = res
        # mean overall per arm over delivered
        qual["mean_overall_by_arm"] = {
            arm: round(statistics.fmean(v["overall"][0] if False else statistics.fmean(v["overall"]) for k2, arms in unit_scores.items() for a2, v in arms.items() if a2 == arm and v["overall"]), 3)
            for arm in g.ARMS
            if any(arm in arms for arms in unit_scores.values())
        }
        out["blind_quality"] = qual
        # Tier-3 pedagogical score vs blind overall (ON arm)
        xs, ys = [], []
        for r in runs:
            if r["arm"] == "ON" and r["delivered"]:
                ps = (r.get("exp14_effort") or {}).get("pedagogical_score")
                v = unit_scores.get((r["scenario_id"], r["rep"]), {}).get("ON", {}).get("overall")
                if ps is not None and v:
                    xs.append(float(ps))
                    ys.append(statistics.fmean(v))
        out["tier3_score_vs_blind_overall"] = {"n": len(xs), "spearman": spearman(xs, ys), "score_values": sorted(set(xs))}
    ANALYSIS_PATH.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str))
    print(json.dumps(out, indent=1, ensure_ascii=False, default=str))


def spearman(x: list[float], y: list[float]) -> float | None:
    if len(x) < 4:
        return None

    def rank(v: list[float]) -> list[float]:
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2 + 1
            i = j + 1
        return r

    rx, ry = rank(x), rank(y)
    mx, my = statistics.fmean(rx), statistics.fmean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry, strict=True))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return round(num / den, 3) if den else None


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "analyze"
    if cmd == "judge":
        asyncio.run(judge_phase(float(sys.argv[2]) if len(sys.argv) > 2 else 9.5))
    else:
        analyze()
