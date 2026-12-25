"""Experiment 20: planning-only latency (EVAL-07 / NFR-PERF-001) on the EXP-19 goal set.

Measures milestone generation + task decomposition + schedule apply through the real use
cases, without the Prove/Weekly/Monthly/Judge layers of EXP-19. Live runs cost money.

Example (from the repository root):
    LLM_BASE_URL=http://127.0.0.1:8045 uv --directory backend run python \\
        ../scripts/experiments/exp_20_planning_latency.py --trials 2 --concurrency 2
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from statistics import fmean
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from src.shared_kernel.config import get_settings
from tests.ai_evals.five_layer.judge_and_sim import (
    EvidenceAnchoredJudge,
    LearnerSimulator,
)
from tests.ai_evals.five_layer.ports import BudgetExceededError, BudgetTracker
from tests.ai_evals.five_layer.runner import (
    EVAL07_LATENCY_TARGET_S,
    EVAL08_COST_TARGET_USD,
    EVAL08_LONG_COST_PER_MILESTONE_USD,
    _percentile,
    build_default_provider_factory,
    load_diverse_goals,
    nfr_perf_001_budget_s,
    run_chained_e2e_trial,
    split_by_roadmap_length,
)

DEFAULT_OUTPUT = REPO_ROOT / "docs" / "experiments" / "exp_20_planning_latency"


def summarize(
    runs: list[dict[str, Any]], *, mock: bool = False, expected_runs: int | None = None
) -> dict[str, Any]:
    done = [r for r in runs if r["status"] == "COMPLETED"]
    standard, long = split_by_roadmap_length(done)
    complete = len(done) == (len(runs) if expected_runs is None else expected_runs) and bool(done)
    eligible = complete and not mock

    def seconds(r: dict[str, Any]) -> float:
        return float(r["latencies_ms"]["planning_total_ms"]) / 1000

    # Interpolate in milliseconds to avoid comparing a seconds value rounded to 3 decimals.
    p95_ms = _percentile([r["latencies_ms"]["planning_total_ms"] for r in standard], 95)
    standard_cost = fmean(r["planning_cost_usd"] for r in standard) if standard else None
    long_cost = fmean(r["planning_cost_usd"] / r["milestone_count"] for r in long) if long else None
    # A draft can pass both gates and still require explicit partial-schedule consent.
    audits = [r["audits"]["layer2_tasks_schedule"] for r in done]
    missing = [audit["structural"]["unscheduled_count"] for audit in audits]
    summary: dict[str, Any] = {
        "tasks_total": sum(a["tasks_count"] for a in audits),
        "unscheduled_tasks": sum(missing),
        "runs_with_unscheduled_tasks": sum(n > 0 for n in missing),
        "coverage_violations": sum(a["coverage_violations_count"] for a in audits),
        "pedagogy_hard_violations": sum(a["pedagogy_hard_violations_count"] for a in audits),
        "local_pedagogy_hard_violations": sum(
            a["local_pedagogy_hard_violations_count"] for a in audits
        ),
        "all_expected_completed": complete,
        "measurement_scope": "Local use cases with in-memory SSE store, no network SSE",
        "long_runs": len(long),
        "standard_p95_meets_eval07": (
            p95_ms <= EVAL07_LATENCY_TARGET_S * 1000 if eligible and standard else None
        ),
        "standard_cost_mean_usd": standard_cost,
        "standard_cost_meets_eval08": (
            standard_cost <= EVAL08_COST_TARGET_USD
            if eligible and standard_cost is not None
            else None
        ),
        "long_cost_per_milestone_usd": long_cost,
        "long_cost_meets_eval08": (
            long_cost <= EVAL08_LONG_COST_PER_MILESTONE_USD
            if eligible and long_cost is not None
            else None
        ),
        "eval07_target_s": EVAL07_LATENCY_TARGET_S,
        "eval08_target_usd": EVAL08_COST_TARGET_USD,
        "eval08_long_target_usd_per_milestone": EVAL08_LONG_COST_PER_MILESTONE_USD,
        "planning_cost_mean_usd": fmean(r["planning_cost_usd"] for r in done) if done else None,
        "runs": len(runs),
        "completed": len(done),
        "failures": [
            {k: r.get(k) for k in ("scenario_id", "trial_idx", "error_type", "error_message")}
            for r in runs
            if r["status"] != "COMPLETED"
        ],
        "over_target": sum(seconds(r) > EVAL07_LATENCY_TARGET_S for r in standard),
        "over_cap": sum(seconds(r) > nfr_perf_001_budget_s(r["milestone_count"]) for r in done),
        "standard_runs": len(standard),
        "standard_planning_p95_s": p95_ms / 1000 if standard else None,
        "layer1_passed": sum(bool(r["audits"]["layer1_milestone"]["passed"]) for r in done),
        "layer2_passed": sum(bool(r["audits"]["layer2_tasks_schedule"]["passed"]) for r in done),
        "cost_usd": round(sum(r["planning_cost_usd"] for r in done), 4),
    }
    for key in ("layer1_milestone_ms", "layer2_decomposer_ms", "planning_total_ms"):
        values = [r["latencies_ms"][key] / 1000 for r in done]
        summary[key.removesuffix("_ms")] = {
            "p50_s": _percentile(values, 50),
            "p95_s": _percentile(values, 95),
            "max_s": round(max(values, default=0.0), 3),
        }
    return summary


async def run(args: argparse.Namespace) -> None:
    output: Path = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    runs_path = output / "runs.jsonl"
    previous: list[dict[str, Any]] = []
    if runs_path.exists():
        if not args.resume:
            raise SystemExit(f"{runs_path} already exists; use --resume or another --output-dir")
        previous = [json.loads(line) for line in runs_path.read_text("utf-8").splitlines()]
    settings = get_settings()
    tracker = BudgetTracker(
        cap_usd=args.budget,
        soft_stop_usd=args.budget * 0.95,
        path=output / "budget.json",
    )
    provider_factory = build_default_provider_factory(live=not args.mock)
    # Never invoked in planning-only mode; required by the shared runner signature.
    simulator = LearnerSimulator(live=False, budget_tracker=tracker)
    judge = EvidenceAnchoredJudge(live=False, judge_model="unused", budget_tracker=tracker)
    goals = [
        g
        for g in load_diverse_goals()
        if not args.scenario or any(str(g["scenario_id"]).startswith(s) for s in args.scenario)
    ]
    slots = asyncio.Semaphore(args.concurrency)
    # A resumed run retries failures but keeps them on record in runs.jsonl.
    runs = [r for r in previous if r["status"] == "COMPLETED"]
    finished = {(r["scenario_id"], r["trial_idx"]) for r in runs}

    async def one(goal: dict[str, Any], trial: int) -> None:
        async with slots:
            if tracker.is_soft_stopped:
                return
            try:
                record = await run_chained_e2e_trial(
                    goal,
                    trial,
                    live=not args.mock,
                    provider_factory=provider_factory,
                    simulator=simulator,
                    judge=judge,
                    budget_tracker=tracker,
                    skip_http_check=True,
                    planning_only=True,
                )
            except BudgetExceededError:
                return
        runs.append(record)
        with runs_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        total = record["latencies_ms"].get("planning_total_ms", 0) / 1000
        print(record["scenario_id"], trial, record["status"], f"{total:.1f}s", flush=True)

    expected = len(goals) * args.trials
    await asyncio.gather(
        *(
            one(g, t)
            for t in range(1, args.trials + 1)
            for g in goals
            if (g["scenario_id"], t) not in finished
        )
    )
    summary = {
        "config": {
            "mock": args.mock,
            "trials": args.trials,
            "scenario_concurrency": args.concurrency,
            "milestone_thinking": settings.ai_milestone_thinking_level,
            "decomposer_concurrency": settings.ai_decomposer_max_concurrency,
            "llm_concurrency": settings.ai_max_concurrent_llm_requests,
        },
        "expected_runs": expected,
        "failed_attempts_before_resume": len(previous) - len(finished),
        **summarize(runs, mock=args.mock, expected_runs=expected),
    }
    (output / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mock", action="store_true", help="Offline smoke run, $0.")
    parser.add_argument("--trials", type=int, default=2)
    parser.add_argument("--concurrency", type=int, default=2, help="Concurrent scenarios.")
    parser.add_argument("--budget", type=float, default=3.0, help="Hard USD cap.")
    parser.add_argument("--scenario", action="append", help="Scenario id prefix; repeatable.")
    parser.add_argument("--resume", action="store_true", help="Run only missing/failed trials.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    main()
