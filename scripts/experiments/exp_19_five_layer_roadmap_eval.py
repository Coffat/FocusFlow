"""Experiment 19: Reusable 5-Layer FocusFlow Roadmap & Adaptive Learning Loop Evaluation CLI.

Runs the 3-tier (Tier A Deterministic + Tier B Evidence-Anchored 22D Judge + Tier C Blind Pack)
evaluation suite across the 18 diverse closed-loop goals and 20 controlled edge cases.

Examples:
    uv --directory backend run python ../scripts/experiments/exp_19_five_layer_roadmap_eval.py --mock --pilot
    LLM_BASE_URL=http://127.0.0.1:8045 uv --directory backend run python ../scripts/experiments/exp_19_five_layer_roadmap_eval.py --live --pilot
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from src.shared_kernel.config import get_settings  # noqa: E402
from tests.ai_evals.five_layer.runner import run_five_layer_eval  # noqa: E402

DEFAULT_OUTPUT_DIR = REPO_ROOT / "docs" / "experiments" / "exp_19_five_layer_eval"


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--mock",
        action="store_true",
        help="Run offline with deterministic FiveLayerMockLLMAdapter ($0 cost, default).",
    )
    mode_group.add_argument(
        "--live",
        action="store_true",
        help="Run live against configured LLM gateway (requires LLM_BASE_URL & LLM_API_KEY).",
    )
    parser.add_argument(
        "--pilot",
        action="store_true",
        help="Smoke-test subset: 2 diverse goals x 1 trial + 4 edge cases.",
    )
    parser.add_argument(
        "--trials",
        type=int,
        default=2,
        help="Number of trials per diverse goal (default: 2; forced to 1 when --pilot).",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=2,
        help="Maximum concurrent scenarios/cases (default: 2).",
    )
    parser.add_argument(
        "--budget",
        type=float,
        default=5.0,
        help="Hard USD budget cap for live mode (default: 5.0; soft-stop at 95%%).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Output directory for JSONL checkpoints, summary.json, and blind pack (default: {DEFAULT_OUTPUT_DIR}).",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from existing JSONL checkpoints in --output-dir without re-running completed units.",
    )
    parser.add_argument(
        "--skip-http-check",
        action="store_true",
        help="Skip SSRF-safe live HTTP liveness probing for learning resource URLs.",
    )
    parser.add_argument(
        "--only-chained",
        action="store_true",
        help="Run only the chained 5-layer E2E diverse goals.",
    )
    parser.add_argument(
        "--only-edge",
        action="store_true",
        help="Run only the 20 controlled edge cases (P01..P10, W01..W05, M01..M05).",
    )
    parser.add_argument(
        "--judge-model",
        type=str,
        default=None,
        help="Override Tier B judge model (default: settings.llm_model_high).",
    )
    parser.add_argument(
        "--sim-model",
        type=str,
        default="gemini-4-hydrogen-low",
        help="Model for live LearnerSimulator Prove answer synthesis (default: gemini-4-hydrogen-low).",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    live = bool(args.live)
    judge_model = args.judge_model or (
        getattr(get_settings(), "llm_model_high", "") or "gemini-4-hydrogen-high"
    )
    out_dir = args.output_dir
    if not out_dir.is_absolute():
        out_dir = (Path.cwd() / out_dir).resolve()

    summary = asyncio.run(
        run_five_layer_eval(
            live=live,
            pilot=bool(args.pilot),
            trials=int(args.trials),
            concurrency=int(args.concurrency),
            budget_cap_usd=float(args.budget),
            output_dir=out_dir,
            resume=bool(args.resume),
            skip_http_check=bool(args.skip_http_check),
            only_chained=bool(args.only_chained),
            only_edge=bool(args.only_edge),
            judge_model=judge_model,
            sim_model=str(args.sim_model),
        )
    )
    compact = {
        "mode": summary["run_config"]["mode"],
        "output_dir": str(out_dir),
        "chained_e2e": {
            "trials_total": summary["chained_e2e"]["trials_total"],
            "trials_completed": summary["chained_e2e"]["trials_completed"],
            "pass_at_1": summary["chained_e2e"]["pass_at_1"],
            "pass_pow_2": summary["chained_e2e"]["pass_pow_2"],
            "layer_pass_rates": summary["chained_e2e"]["layer_pass_rates"],
        },
        "controlled_edge_cases": summary["controlled_edge_cases"],
        "budget_total_usd": summary.get("budget", {}).get("total_usd", 0.0),
        "blind_pack": summary.get("blind_pack", {}),
    }
    print(json.dumps(compact, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
