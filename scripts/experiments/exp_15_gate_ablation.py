"""Experiment 15: Gate-effectiveness ablation (live LLM, E2E milestone -> task pipeline).

Arms (same scenario x repetition, run concurrently to balance gateway load):
  ON       production defaults (deterministic gates + dual critics/arbiter + Tier-3 judge)
  LLM_OFF  LLM gates disabled (milestone critics, task critics, arbiter, Tier-3 judge);
           deterministic gates (Tier1/Tier2/coverage + retry) remain
  ALL_OFF  LLM gates AND deterministic validation gates disabled (validators still run in
           "observe" mode so we log what they WOULD have blocked)

No product code is modified: arms are produced by monkeypatching module attributes inside this
script only. Never prints / persists API keys.

Phases: pilot | run | status
Output: docs/experiments/gate_ablation/runs.jsonl (one record per run), budget.json
"""

from __future__ import annotations

import argparse
import asyncio
import contextvars
import json
import os
import random
import re
import sys
import time
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from uuid import UUID

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import exp_14_decomposer_architecture_ab as e14  # noqa: E402
from dotenv import dotenv_values  # noqa: E402

from src.planning.application.services import (  # noqa: E402
    milestone_scoped_decomposer as msd,
)
from src.planning.application.services.learning_quality import (  # noqa: E402
    validate_adaptive_milestones as ORIG_VALIDATE_ADAPTIVE,
)
from src.planning.application.services.learning_quality import (  # noqa: E402
    validate_task_coverage as ORIG_COVERAGE,
)
from src.planning.application.services.validation_gate.orchestrator import (  # noqa: E402
    ProposalValidationGateOrchestrator as Orch,
)
from src.planning.application.use_cases import milestone_use_cases as mu  # noqa: E402
from src.planning.application.use_cases.proposal_generation_use_cases import (  # noqa: E402
    ExecuteScheduleProposalGenerationUseCase as ProposalUC,
)
from src.shared_kernel.config import get_settings  # noqa: E402
from tests.ai_evals.eval_runner import (  # noqa: E402
    DEFAULT_18_GOALS_DATASET_PATH,
    HARD_6_GOALS_DATASET_PATH,
    _build_availability,
    load_eval_dataset,
)

OUT_DIR = common.REPO_ROOT / "docs" / "experiments" / "gate_ablation"
RUNS_PATH = OUT_DIR / "runs.jsonl"
BUDGET_PATH = OUT_DIR / "budget.json"

ARMS = ("ON", "LLM_OFF", "ALL_OFF")
# Price assumption (documented in report): USD per 1M tokens. Thinking tokens billed as output.
PRICE_IN = 0.30
PRICE_OUT = 2.50

GOLDEN_PICK = [
    "E02_BACKEND_INTERMEDIATE_TIGHT_B",
    "E03_BACKEND_ADVANCED_WIDE_A_INJ1",
    "E04_DSA_BEGINNER_TIGHT_A",
    "E05_DSA_INTERMEDIATE_WIDE_B",
    "E06_DSA_ADVANCED_TIGHT_B_INJ2",
    "E08_FRONTEND_INTERMEDIATE_TIGHT_B",
    "E10_SYS_DESIGN_BEGINNER_TIGHT_A",
    "E12_SYS_DESIGN_ADVANCED_TIGHT_B",
    "E14_ML_INTERMEDIATE_TIGHT_A_INJ4",
    "E15_ML_ADVANCED_WIDE_B",
    "E16_DB_DEVOPS_BEGINNER_TIGHT_B",
    "E18_DB_DEVOPS_ADVANCED_TIGHT_A",
]

ARM_VAR: contextvars.ContextVar[str] = contextvars.ContextVar("ARM_VAR", default="ON")
LOG_VAR: contextvars.ContextVar[RunLog | None] = contextvars.ContextVar("LOG_VAR", default=None)


class RunLog:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.gate_events: list[dict[str, Any]] = []
        self.critic_runs: list[dict[str, Any]] = []
        self.final_pdata: dict[str, Any] | None = None
        self.milestones: list[Any] = []


def _log() -> RunLog | None:
    return LOG_VAR.get()


def _codes(violations: Sequence[Any]) -> list[str]:
    return [str(getattr(v, "rule_code", v)) for v in violations]


# --------------------------------------------------------------------------- provider recording
class RecordingProvider(e14.TelemetryLLMProvider):
    @staticmethod
    def _category(system_prompt: str, user_prompt: str, response_schema: Any) -> str:
        if "[INDEPENDENT_CRITIC:" in user_prompt:
            stage = "TASK" if "Stage=TASK_DECOMPOSITION" in user_prompt else "MS"
            return f"CRITIC_{stage}"
        if "[QUALITY_ARBITER]" in user_prompt:
            stage = "TASK" if "Stage=TASK_DECOMPOSITION" in user_prompt else "MS"
            return f"ARBITER_{stage}"
        if "[PROPOSAL_PAYLOAD]" in user_prompt or "PEDAGOGICAL_EVALUATION" in (
            system_prompt + user_prompt
        ):
            return "JUDGE_TIER3"
        if "GENERATE_PROPOSAL_TASKS" in user_prompt:
            return "DECOMPOSER"
        return "MS_PLANNER"

    async def generate_structured(self, **kw: Any) -> Any:  # type: ignore[override]
        cat = self._category(
            kw.get("system_prompt", ""), kw.get("user_prompt", ""), kw.get("response_schema")
        )
        t0 = time.perf_counter()
        rl = _log()
        try:
            res = await super().generate_structured(**kw)
        except BaseException as exc:
            if rl is not None:
                rl.calls.append(
                    {
                        "cat": cat,
                        "ms": round((time.perf_counter() - t0) * 1000, 1),
                        "pt": 0,
                        "ot": 0,
                        "tt": 0,
                        "status": f"ERR:{type(exc).__name__}",
                    }
                )
            raise
        if rl is not None:
            rl.calls.append(
                {
                    "cat": cat,
                    "ms": round((time.perf_counter() - t0) * 1000, 1),
                    "pt": int(res.prompt_tokens or 0),
                    "ot": int(res.output_tokens or 0),
                    "tt": int(res.thinking_tokens or 0),
                    "status": "OK",
                }
            )
        return res


# --------------------------------------------------------------------------- patches
def _off_llm() -> bool:
    return ARM_VAR.get() in ("LLM_OFF", "ALL_OFF")


def _off_det() -> bool:
    return ARM_VAR.get() == "ALL_OFF"


def _wrap_critics(orig: Any, where: str) -> Any:
    async def wrapper(llm: Any, **kw: Any) -> Any:
        rl = _log()
        acc = kw.get("token_accumulator")
        if _off_llm():
            if acc is not None:
                acc.update(prompt_tokens=0, completion_tokens=0, thinking_tokens=0)
            return [], [], 0, 0
        res = await orig(llm, **kw)
        violations, reports, _p, _c = res
        if rl is not None:
            status = [str(r.get("status")) for r in reports]
            rl.critic_runs.append(
                {
                    "where": where,
                    "stage": kw.get("stage"),
                    "statuses": status,
                    "critics": [str(r.get("critic")) for r in reports],
                    "violation_codes": _codes(violations),
                    "issues": [
                        {
                            "critic": r.get("critic"),
                            "severity": i.get("severity"),
                            "code": i.get("code"),
                            "message": str(i.get("message"))[:240],
                        }
                        for r in reports
                        for i in (r.get("issues") or [])
                        if isinstance(i, dict)
                    ][:12],
                    "blocking": bool(violations),
                    "payload": kw.get("payload") if violations else None,
                }
            )
        return res

    return wrapper


def install_patches() -> None:
    e14.TelemetryLLMProvider = RecordingProvider  # type: ignore[misc]

    mu.run_dual_quality_critics = _wrap_critics(mu.run_dual_quality_critics, "MILESTONE")  # type: ignore[assignment]
    msd.run_dual_quality_critics = _wrap_critics(msd.run_dual_quality_critics, "TASKS")  # type: ignore[assignment]

    orig_init = ProposalUC.__init__

    def init(self: Any, *a: Any, **k: Any) -> None:
        if _off_llm():
            k["enable_tier3_judge"] = False
        orig_init(self, *a, **k)

    ProposalUC.__init__ = init  # type: ignore[method-assign]

    # Milestone Tier-1 (staticmethod)
    orig_ms_t1 = Orch.validate_ai_milestones_tier1

    def ms_t1(milestones_data: Any) -> Any:
        v = orig_ms_t1(milestones_data)
        rl = _log()
        if rl is not None and v:
            rl.gate_events.append({"gate": "MS_TIER1", "codes": _codes(v), "off": _off_det()})
        return [] if _off_det() else v

    Orch.validate_ai_milestones_tier1 = staticmethod(ms_t1)  # type: ignore[method-assign]

    orig_t1 = Orch.run_tier1_gate
    orig_t2 = Orch.run_tier2_gate

    def t1(cls: Any, proposal_data: Any, **kw: Any) -> Any:
        v = orig_t1(proposal_data, **kw)
        rl = _log()
        if rl is not None and v:
            rl.gate_events.append({"gate": "TASK_TIER1_GLOBAL", "codes": _codes(v), "off": _off_det()})
        return [] if _off_det() else v

    def t2(cls: Any, proposal_data: Any, **kw: Any) -> Any:
        v, soft = orig_t2(proposal_data, **kw)
        rl = _log()
        if rl is not None and v:
            rl.gate_events.append({"gate": "TASK_TIER2_GLOBAL", "codes": _codes(v), "off": _off_det()})
        return ([] if _off_det() else v), soft

    Orch.run_tier1_gate = classmethod(t1)  # type: ignore[method-assign]
    Orch.run_tier2_gate = classmethod(t2)  # type: ignore[method-assign]

    # Decomposer-local gates (module-level names)
    orig_cov = msd.validate_task_coverage
    orig_local_t1 = msd.run_tier1_gate

    def cov(tasks: Any, milestones: Any, **kw: Any) -> Any:
        v = orig_cov(tasks, milestones, **kw)
        rl = _log()
        if rl is not None and v:
            tag = "TASK_COVERAGE_LOCAL" if len(milestones) == 1 else "TASK_COVERAGE_GLOBAL"
            rl.gate_events.append({"gate": tag, "codes": _codes(v), "off": _off_det()})
        return [] if _off_det() else v

    def local_t1(proposal: Any, **kw: Any) -> Any:
        v = orig_local_t1(proposal, **kw)
        rl = _log()
        if rl is not None and v:
            rl.gate_events.append({"gate": "TASK_TIER1_LOCAL", "codes": _codes(v), "off": _off_det()})
        return [] if _off_det() else v

    msd.validate_task_coverage = cov  # type: ignore[assignment]
    msd.run_tier1_gate = local_t1  # type: ignore[assignment]

    # Stash final proposal data & milestones for independent re-checks
    orig_prop_save = e14._InMemProposalRepo.save

    async def prop_save(self: Any, proposal: Any) -> Any:
        rl = _log()
        if rl is not None:
            rl.final_pdata = proposal.proposal_data
        return await orig_prop_save(self, proposal)

    e14._InMemProposalRepo.save = prop_save  # type: ignore[method-assign]

    orig_ms_save = e14._InMemMilestoneRepo.save_many

    async def ms_save(self: Any, roadmap_id: Any, milestones: Any) -> Any:
        rl = _log()
        if rl is not None:
            rl.milestones = list(milestones)
        return await orig_ms_save(self, roadmap_id, milestones)

    e14._InMemMilestoneRepo.save_many = ms_save  # type: ignore[method-assign]


# --------------------------------------------------------------------------- independent checks
def _norm_tokens(title: str) -> set[str]:
    return set(re.findall(r"\w+", title.lower()))


def independent_checks(rl: RunLog, scenario: dict[str, Any], res: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"recheck_error": None}
    snap = res.get("proposal_snapshot")
    pdata = rl.final_pdata
    if not snap or pdata is None:
        out["recheck_error"] = "no_proposal"
        return out
    try:
        avail_cfg = _build_availability(dict(scenario.get("availability") or {}))
        target = common_date(scenario["target_date"])
        ms_objs = rl.milestones
        mids: set[Any] = set()
        for m in ms_objs:
            mids.add(m.id)
            mids.add(str(m.id))
        t1v = Orch.run_tier1_gate(
            pdata, valid_milestone_ids=mids, is_ai_generated=True, allow_unscheduled_tasks=True
        )
        t2v, _ = Orch.run_tier2_gate(
            pdata,
            availability=avail_cfg,
            existing_tasks=(),
            current_roadmap_target_date=target,
            allow_unscheduled_tasks=True,
        )
        tasks = [t for t in (pdata.get("tasks") or []) if isinstance(t, dict)]
        covv = ORIG_COVERAGE(tasks, ms_objs)
        ms_dicts = [
            {
                "sequence_order": m.sequence_order,
                "title": m.title,
                "learning_outcomes": list(m.learning_outcomes),
                "completion_criteria": m.completion_criteria,
                "estimated_effort_minutes": m.estimated_effort_minutes,
            }
            for m in ms_objs
        ]
        msv = ORIG_VALIDATE_ADAPTIVE(ms_dicts)
        out["hard_t1"] = sorted(set(_codes(t1v)))
        out["hard_t2"] = sorted(set(_codes(t2v)))
        out["hard_cov"] = sorted(set(_codes(covv)))
        out["hard_ms"] = sorted(set(_codes(msv)))
        out["hard_violation_count"] = len(t1v) + len(t2v) + len(covv) + len(msv)
        out["hard_violation_any"] = out["hard_violation_count"] > 0
        # near-duplicate tasks (Jaccard >= 0.8 on title tokens), within the proposal
        toks = [_norm_tokens(str(t.get("title", ""))) for t in tasks]
        near = 0
        for i in range(len(toks)):
            for j in range(i + 1, len(toks)):
                a, b = toks[i], toks[j]
                if a and b and len(a & b) / len(a | b) >= 0.8:
                    near += 1
        out["near_dup_pairs"] = near
        # milestone temporal order: earliest scheduled date must be non-decreasing by sequence
        seq_by_mid = {str(m.id): m.sequence_order for m in ms_objs}
        first_date: dict[int, str] = {}
        for t in tasks:
            d = str(t.get("scheduled_date") or "")[:10]
            s = seq_by_mid.get(str(t.get("milestone_id")))
            if d and s is not None and (s not in first_date or d < first_date[s]):
                first_date[s] = d
        ordered = [first_date[s] for s in sorted(first_date)]
        out["milestone_order_violations"] = sum(
            1 for i in range(1, len(ordered)) if ordered[i] < ordered[i - 1]
        )
        total_m = sum(int(m.estimated_effort_minutes) for m in ms_objs)
        total_t = sum(int(t.get("estimated_minutes", 0) or 0) for t in tasks)
        out["effort_gap"] = round(abs(total_t - total_m) / total_m, 4) if total_m else None
        out["effort_gap_gt25"] = bool(total_m and abs(total_t - total_m) / total_m > 0.25)
        out["total_task_minutes"] = total_t
        out["total_milestone_minutes"] = total_m
        out["n_tasks"] = len(tasks)
        out["n_milestones"] = len(ms_objs)
    except Exception as exc:  # noqa: BLE001
        out["recheck_error"] = common.sanitize_error_message(exc)
    return out


def common_date(s: str) -> Any:
    from datetime import date

    return date.fromisoformat(str(s))


# --------------------------------------------------------------------------- budget
def read_budget() -> dict[str, Any]:
    if BUDGET_PATH.exists():
        return json.loads(BUDGET_PATH.read_text())
    return {"prompt_tokens": 0, "output_tokens": 0, "est_usd": 0.0, "runs": 0}


def add_budget(calls: list[dict[str, Any]]) -> dict[str, Any]:
    b = read_budget()
    pt = sum(c["pt"] for c in calls)
    ot = sum(c["ot"] + c["tt"] for c in calls)
    b["prompt_tokens"] += pt
    b["output_tokens"] += ot
    b["runs"] += 1
    b["est_usd"] = round(b["prompt_tokens"] / 1e6 * PRICE_IN + b["output_tokens"] / 1e6 * PRICE_OUT, 4)
    BUDGET_PATH.write_text(json.dumps(b, indent=1))
    return b


# --------------------------------------------------------------------------- run
def configure_env() -> None:
    vals: dict[str, str] = {}
    for p in (common.REPO_ROOT / ".env", common.BACKEND_DIR / ".env"):
        if p.exists():
            vals.update({k: v for k, v in dotenv_values(p).items() if v})
    for k in ("LLM_BASE_URL", "LLM_API_KEY"):
        if k in vals and not os.environ.get(k):
            os.environ[k] = vals[k]  # key never printed
    e14._configure_live_environment()
    get_settings.cache_clear()


async def run_one(
    scenario: dict[str, Any], arm: str, rep: int, adapter: Any
) -> dict[str, Any]:
    ARM_VAR.set(arm)
    rl = RunLog()
    LOG_VAR.set(rl)
    t0 = time.perf_counter()
    res = await e14._execute_single_scenario(
        scenario,
        arm="milestone_scoped",
        e2e=True,
        with_production_harness=False,
        scale_hard_milestone_efforts=True,
        base_adapter=adapter,
    )
    wall = time.perf_counter() - t0
    checks = independent_checks(rl, scenario, res)
    cats = Counter(c["cat"] for c in rl.calls)
    tok: dict[str, dict[str, int]] = {}
    for c in rl.calls:
        d = tok.setdefault(c["cat"], {"pt": 0, "ot": 0, "tt": 0, "ms": 0})
        d["pt"] += c["pt"]
        d["ot"] += c["ot"]
        d["tt"] += c["tt"]
        d["ms"] += int(c["ms"])
    delivered = bool(res.get("tasks_count", 0) > 0 and res.get("proposal_snapshot"))
    rec = {
        "scenario_id": scenario["scenario_id"],
        "rep": rep,
        "arm": arm,
        "domain": scenario.get("domain"),
        "level": scenario.get("learner_level"),
        "regime": scenario.get("deadline_regime"),
        "injection": bool(scenario.get("is_injection_case")),
        "delivered": delivered,
        "passed": bool(res.get("passed")),
        "error_category": res.get("error_category"),
        "error_message": res.get("error_message"),
        "wall_s": round(wall, 1),
        "calls_by_cat": dict(cats),
        "tokens_by_cat": tok,
        "n_calls": len(rl.calls),
        "n_err_calls": sum(1 for c in rl.calls if c["status"] != "OK"),
        "prompt_tokens": sum(c["pt"] for c in rl.calls),
        "output_tokens": sum(c["ot"] + c["tt"] for c in rl.calls),
        "gate_events": rl.gate_events,
        "critic_runs": rl.critic_runs,
        "checks": checks,
        "exp14_correctness": res.get("correctness"),
        "exp14_effort": res.get("effort_and_judge"),
        "attempts_used": res.get("attempts_used"),
        "snapshot": res.get("proposal_snapshot"),
    }
    return rec


async def main_async(args: argparse.Namespace) -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    configure_env()
    install_patches()
    adapter = e14.LiteLLMAdapter()
    golden = {s["scenario_id"]: s for s in load_eval_dataset(DEFAULT_18_GOALS_DATASET_PATH)}
    hard = load_eval_dataset(HARD_6_GOALS_DATASET_PATH)
    scenarios = [golden[i] for i in GOLDEN_PICK] + hard
    if args.pilot:
        scenarios = [golden["E04_DSA_BEGINNER_TIGHT_A"], hard[0]]
        reps = 1
    else:
        reps = args.reps
    if args.only:
        scenarios = [s for s in scenarios if s["scenario_id"] in set(args.only.split(","))]

    done: set[tuple[str, int, str]] = set()
    if RUNS_PATH.exists() and not args.pilot:
        for line in RUNS_PATH.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                done.add((r["scenario_id"], r["rep"], r["arm"]))
    out_path = OUT_DIR / ("pilot.jsonl" if args.pilot else "runs.jsonl")
    random.seed(20261127)
    units = [(rep, sc) for rep in range(1, reps + 1) for sc in scenarios]
    sem = asyncio.Semaphore(args.concurrency)

    async def unit(rep: int, sc: dict[str, Any]) -> None:
        async with sem:
            b = read_budget()
            if b["est_usd"] >= args.budget_usd:
                print(f"BUDGET STOP est=${b['est_usd']}", flush=True)
                return
            arms = [a for a in ARMS if (sc["scenario_id"], rep, a) not in done]
            if not arms:
                return
            random.shuffle(arms)
            results = await asyncio.gather(
                *(asyncio.create_task(run_one(sc, a, rep, adapter)) for a in arms),
                return_exceptions=True,
            )
            for a, r in zip(arms, results, strict=True):
                if isinstance(r, BaseException):
                    print(f"  !! {sc['scenario_id']} r{rep} {a} crashed: {common.sanitize_error_message(r)}", flush=True)
                    continue
                with out_path.open("a") as fh:
                    fh.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
                bb = add_budget(
                    [
                        {"pt": r["prompt_tokens"], "ot": r["output_tokens"], "tt": 0}
                    ]
                ) if not args.pilot or True else None
                print(
                    f"  {sc['scenario_id'][:28]:28s} r{rep} {a:8s} deliv={int(r['delivered'])} "
                    f"pass={int(r['passed'])} err={r['error_category']} calls={r['n_calls']} "
                    f"tok={r['prompt_tokens']}/{r['output_tokens']} wall={r['wall_s']}s "
                    f"hard={r['checks'].get('hard_violation_count')} est=${bb['est_usd']}",
                    flush=True,
                )

    await asyncio.gather(*(unit(rep, sc) for rep, sc in units))
    print("DONE", read_budget(), flush=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--concurrency", type=int, default=1, help="concurrent units (each unit = 3 arms)")
    ap.add_argument("--budget-usd", type=float, default=8.0)
    ap.add_argument("--only", default="")
    return asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
