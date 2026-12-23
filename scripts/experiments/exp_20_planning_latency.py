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
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from src.shared_kernel.config import get_settings  # noqa: E402
from tests.ai_evals.five_layer.judge_and_sim import (  # noqa: E402
    EvidenceAnchoredJudge,
    LearnerSimulator,
)
from tests.ai_evals.five_layer.ports import BudgetExceededError, BudgetTracker  # noqa: E402
from tests.ai_evals.five_layer.runner import (  # noqa: E402
    EVAL07_LATENCY_TARGET_S,
    NFR_PERF_001_CAP_S,
    _percentile,
    build_default_provider_factory,
    load_diverse_goals,
    run_chained_e2e_trial,
)

DEFAULT_OUTPUT = REPO_ROOT / "docs" / "experiments" / "exp_20_planning_latency"


def summarize(runs: list[dict[str, Any]]) -> dict[str, Any]:
    done = [r for r in runs if r["status"] == "COMPLETED"]
    totals = [r["latencies_ms"]["planning_total_ms"] / 1000 for r in done]
    summary: dict[str, Any] = {
        "runs": len(runs),
        "completed": len(done),
        "failures": [
            {k: r.get(k) for k in ("scenario_id", "trial_idx", "error_type", "error_message")}
            for r in runs
            if r["status"] != "COMPLETED"
        ],
        "over_target": sum(t > EVAL07_LATENCY_TARGET_S for t in totals),
        "over_cap": sum(t >= NFR_PERF_001_CAP_S for t in totals),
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
        cap_usd=args.budget, soft_stop_usd=args.budget * 0.95, path=output / "budget.json"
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
        **summarize(runs),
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
