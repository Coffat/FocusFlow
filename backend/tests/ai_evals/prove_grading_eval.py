"""Golden evaluation of Prove Mode grading quality (UC-20 acceptance: fake takeaways never PROVEN).

Runs every scenario of ``golden_prove_grading_v1.jsonl`` through the REAL
``SubmitMilestoneProofUseCase`` (server-side policy included) with a pluggable LLM provider:

* offline (CI, default): content-aware ``MockLLMAdapter`` heuristics — guards the pipeline and the
  deterministic guardrails (unanswered = 0, threshold, per-question budgets);
* live (manual, ``--live``): the configured real provider — measures the grader itself.

Usage::

    python -m tests.ai_evals.prove_grading_eval            # offline
    python -m tests.ai_evals.prove_grading_eval --live     # real LLM (spends quota)
"""

from __future__ import annotations

import argparse
import asyncio
import json
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from src.evaluation.application.dtos.intelligence import SubmitProofRequestDTO
from src.evaluation.application.use_cases.prove_mode import SubmitMilestoneProofUseCase
from src.evaluation.domain.models.intelligence import MilestoneProof
from src.evaluation.domain.services.prove_mode_policy import ProvePolicyConfig
from src.planning.public_api import MilestoneOwnershipDTO
from src.shared_kernel.application.llm_port import LLMProviderPort
from src.shared_kernel.infrastructure.external_ai.mock_llm_adapter import MockLLMAdapter

DATASET = Path(__file__).parent / "datasets" / "golden_prove_grading_v1.jsonl"
LABELS = ("CORRECT", "SUPERFICIAL", "FAKE", "OFF_TOPIC", "PARTIAL_SKIP")


def load_scenarios() -> list[dict[str, Any]]:
    rows = [json.loads(line) for line in DATASET.read_text().splitlines() if line.strip()]
    ids = [r["scenario_id"] for r in rows]
    if len(ids) != len(set(ids)) or any(r["version"] != 1 for r in rows):
        raise ValueError("Prove golden dataset must have unique version-1 scenario ids")
    if {r["label"] for r in rows} != set(LABELS):
        raise ValueError("Prove golden dataset must cover every label")
    return rows


@dataclass(frozen=True)
class ScenarioResult:
    scenario_id: str
    label: str
    expected_pass: bool
    passed: bool
    score: int


class _Repo:
    def __init__(self, proof: MilestoneProof) -> None:
        self.proof = proof

    async def get_owned_proof(self, proof_id: UUID, user_id: UUID) -> MilestoneProof | None:
        return self.proof if proof_id == self.proof.id and user_id == self.proof.user_id else None

    async def save_proof(self, proof: MilestoneProof) -> None:
        self.proof = proof


class _Ownership:
    def __init__(self, dto: MilestoneOwnershipDTO) -> None:
        self.dto = dto

    async def get_milestone(self, milestone_id: UUID) -> MilestoneOwnershipDTO | None:
        return self.dto if milestone_id == self.dto.milestone_id else None

    async def roadmap_belongs_to(self, roadmap_id: UUID, user_id: UUID) -> bool:
        return roadmap_id == self.dto.roadmap_id and user_id == self.dto.user_id


class _UoW:
    async def commit(self) -> None:
        return None

    async def close(self) -> None:
        return None


async def run_scenario(scenario: dict[str, Any], provider: LLMProviderPort) -> ScenarioResult:
    user_id, milestone_id = uuid4(), uuid4()
    proof = MilestoneProof(
        milestone_id=milestone_id,
        user_id=user_id,
        status="READY",
        questions=[{"id": q["id"], "prompt": q["prompt"]} for q in scenario["questions"]],
        question_meta=list(scenario["questions"]),
    )
    ownership = MilestoneOwnershipDTO(
        milestone_id=milestone_id,
        roadmap_id=uuid4(),
        user_id=user_id,
        title=scenario["milestone_title"],
        learning_outcomes=tuple(scenario["learning_outcomes"]),
        required_concepts=tuple(scenario["concepts"]),
    )
    use_case = SubmitMilestoneProofUseCase(
        _Repo(proof),  # type: ignore[arg-type]
        _UoW(),  # type: ignore[arg-type]
        ownership=_Ownership(ownership),
        llm_provider=provider,
        policy_config=ProvePolicyConfig(),
    )
    res = await use_case.execute(
        user_id,
        milestone_id,
        proof.id,
        SubmitProofRequestDTO(
            answers=[
                {"question_id": qid, "answer": ans} for qid, ans in scenario["answers"].items()
            ],
            confidence=0.8,
        ),
    )
    return ScenarioResult(
        scenario_id=scenario["scenario_id"],
        label=scenario["label"],
        expected_pass=bool(scenario["expected_pass"]),
        passed=res.status == "PASSED",
        score=res.score,
    )


def summarize(results: list[ScenarioResult]) -> dict[str, Any]:
    by_label: dict[str, Counter[str]] = defaultdict(Counter)
    for r in results:
        by_label[r.label]["total"] += 1
        by_label[r.label]["passed"] += int(r.passed)
    negatives = [r for r in results if not r.expected_pass]
    positives = [r for r in results if r.expected_pass]
    return {
        "dataset": DATASET.name,
        "scenarios": len(results),
        "false_pass_rate": round(sum(r.passed for r in negatives) / max(1, len(negatives)), 4),
        "correct_pass_rate": round(sum(r.passed for r in positives) / max(1, len(positives)), 4),
        "pass_rate_by_label": {
            label: round(c["passed"] / c["total"], 4) for label, c in sorted(by_label.items())
        },
        "mean_score_by_label": {
            label: round(
                sum(r.score for r in results if r.label == label)
                / max(1, sum(1 for r in results if r.label == label)),
                1,
            )
            for label in LABELS
        },
        "misclassified": [asdict(r) for r in results if r.passed != r.expected_pass],
    }


async def evaluate(provider: LLMProviderPort) -> dict[str, Any]:
    results = [await run_scenario(s, provider) for s in load_scenarios()]
    return summarize(results)


def _build_provider(live: bool) -> LLMProviderPort:
    if not live:
        return MockLLMAdapter()
    from src.shared_kernel.infrastructure.external_ai.litellm_adapter import LiteLLMAdapter

    return LiteLLMAdapter()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Use the configured real LLM provider")
    args = parser.parse_args()
    report = asyncio.run(evaluate(_build_provider(args.live)))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
