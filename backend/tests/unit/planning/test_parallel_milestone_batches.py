"""Parallel batches of one large milestone and cross-milestone title collisions."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

import pytest
from uuid6 import uuid7

from src.account.public_api import LearnerProfileDTO
from src.planning.application.services.learning_quality import validate_task_coverage
from src.planning.application.services.milestone_scoped_decomposer import (
    MilestoneDecompositionOutcome,
    MilestoneScopedTaskDecomposer,
    reconcile_milestone_proposals,
)
from src.planning.domain.models.milestone import Milestone, MilestoneStatus
from src.planning.domain.models.roadmap import Roadmap, RoadmapStatus
from src.planning.domain.services.validation_types import AvailabilityConfigurationDTO
from src.shared_kernel.application.llm_port import LLMGenerationResult
from src.shared_kernel.config import Settings

NOW = datetime(2026, 12, 1, tzinfo=UTC)


def _milestone(
    roadmap_id: UUID, seq: int, outcomes: int, effort: int, concepts: tuple[str, ...] = ()
) -> Milestone:
    return Milestone(
        id=uuid7(),
        roadmap_id=roadmap_id,
        sequence_order=seq,
        title=f"Cột mốc {seq}",
        learning_outcomes=tuple(f"Kết quả {i + 1}" for i in range(outcomes)),
        completion_criteria="Hoàn thành bài kiểm tra tổng hợp.",
        estimated_effort_minutes=effort,
        required_concepts=concepts,
        status=MilestoneStatus.APPROVED,
        created_at=NOW,
        updated_at=NOW,
    )


def _task(milestone: Milestone, tid: str, title: str, outcome: int, **extra: Any) -> dict[str, Any]:
    return {
        "task_id": tid,
        "milestone_id": str(milestone.id),
        "title": title,
        "description": "Thực hành theo hướng dẫn và ghi lại kết quả.",
        "learning_objective": "Áp dụng được kiến thức vào bài tập cụ thể.",
        "completion_criteria": "Hoàn thành 3 bài tập và viết báo cáo 300 từ.",
        "task_type": "PRACTICE",
        "estimated_minutes": 120,
        "covered_outcome_ids": [f"M{milestone.sequence_order}-O{outcome}"],
        "concept_ids": [],
        "resource_ids": [],
        **extra,
    }


class _BatchLLM:
    """Every batch waits until all batches have started, so sequential execution deadlocks."""

    model_identifier = last_model_used = "stub"
    last_degraded_model_used = False

    def __init__(self, milestone: Milestone, parties: int, *, concept_on_repair: str = "") -> None:
        self.milestone = milestone
        self.barrier = asyncio.Barrier(parties)
        self.concept_on_repair = concept_on_repair
        self.repairs = 0

    async def generate_structured(self, *, user_prompt: str, **_: Any) -> LLMGenerationResult:
        tail = user_prompt.split("[MILESTONE_OUTCOME_BATCH_SCOPE]", 1)[1].strip()
        scope = json.loads(tail.splitlines()[1])
        concepts: list[str] = []
        if "[PREVIOUS_BATCH_TASKS]" in user_prompt:
            self.repairs += 1
            concepts = [self.concept_on_repair]
        else:
            await asyncio.wait_for(self.barrier.wait(), timeout=5)
        index = scope["batch_index"]
        tasks = [
            _task(
                self.milestone,
                f"T{n}",
                f"Bài {index}.{n} về chủ đề riêng",
                int(target["outcome_id"].split("-O")[1]),
                concept_ids=concepts,
                task_type="PROJECT" if index == scope["batch_total"] else "PRACTICE",
            )
            for n, target in enumerate(scope["target_outcomes"], start=1)
        ]
        return LLMGenerationResult(
            payload={
                "tasks": tasks,
                "dependencies": [
                    {"predecessor_id": f"T{n}", "successor_id": f"T{n + 1}", "is_mandatory": True}
                    for n in range(1, len(tasks))
                ],
            },
            prompt_tokens=10,
            output_tokens=20,
            thinking_tokens=0,
            model_id="stub",
        )


async def _decompose(llm: _BatchLLM, milestone: Milestone) -> dict[str, Any]:

    roadmap = Roadmap(
        id=milestone.roadmap_id,
        goal_id=uuid7(),
        user_id=uuid7(),
        title="Lộ trình thử nghiệm",
        description="Lộ trình có một cột mốc lớn.",
        start_date=date(2026, 12, 1),
        target_date=date(2027, 2, 15),
        status=RoadmapStatus.INITIALIZED,
        created_at=NOW,
        updated_at=NOW,
    )
    result = await MilestoneScopedTaskDecomposer(
        llm_provider=llm,  # type: ignore[arg-type]
        enable_tier3_judge=False,
        user_id=roadmap.user_id,
        max_concurrency=6,
    ).decompose_and_validate(
        goal=None,
        roadmap=roadmap,
        milestones=[milestone],
        availability=AvailabilityConfigurationDTO(
            mode="MODE_A",
            default_daily_quota_minutes=180,
            daily_quota_minutes={},
            disabled_weekdays=frozenset(),
            availability_slots=(),
            timezone="UTC",
        ),
        learner_profile=LearnerProfileDTO(
            user_id=roadmap.user_id,
            opt_session_minutes=60,
            estimation_bias_beta=1.0,
            peak_productivity_slots={},
        ),
        reference_date=roadmap.start_date,
    )
    return result.validated_proposal_data


@pytest.mark.asyncio
async def test_batches_of_one_milestone_run_in_parallel_and_stay_ordered() -> None:
    milestone = _milestone(uuid7(), 1, outcomes=6, effort=1800)
    data = await _decompose(_BatchLLM(milestone, parties=2), milestone)

    assert [t["task_id"] for t in data["tasks"]] == ["T1", "T2", "T3", "T4", "T5", "T6"]
    assert [t["covered_outcome_ids"][0] for t in data["tasks"]] == [f"M1-O{i}" for i in range(1, 7)]
    edges = {(d["predecessor_id"], d["successor_id"]) for d in data["dependencies"]}
    assert ("T3", "T4") in edges  # batch sink -> next batch source
    assert all(int(a[1:]) < int(b[1:]) for a, b in edges)


@pytest.mark.asyncio
async def test_whole_milestone_violation_repairs_only_the_last_batch() -> None:
    milestone = _milestone(uuid7(), 1, outcomes=6, effort=1800, concepts=("idempotency",))
    llm = _BatchLLM(milestone, parties=2, concept_on_repair="idempotency")
    data = await _decompose(llm, milestone)

    assert llm.repairs == 1
    assert len(data["tasks"]) == 6
    assert "idempotency" in data["tasks"][-1]["concept_ids"]


class _StallOnceLLM(_BatchLLM):
    stalled = False

    async def generate_structured(self, *, user_prompt: str, **kwargs: Any) -> LLMGenerationResult:
        if not self.stalled:
            self.stalled = True
            await asyncio.Event().wait()
        return await super().generate_structured(user_prompt=user_prompt, **kwargs)


@pytest.mark.asyncio
async def test_one_hung_ai_call_does_not_fail_the_proposal(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = Settings(ai_decomposer_hedge_after_seconds=0.05)
    monkeypatch.setattr(
        "src.planning.application.services.milestone_scoped_decomposer.get_settings",
        lambda: settings,
    )
    milestone = _milestone(uuid7(), 1, outcomes=6, effort=1800)
    data = await asyncio.wait_for(
        _decompose(_StallOnceLLM(milestone, parties=2), milestone), timeout=10
    )
    assert len(data["tasks"]) == 6


def test_same_title_in_two_milestones_does_not_fail_the_job() -> None:
    roadmap_id = uuid7()
    first, second = (_milestone(roadmap_id, seq, outcomes=1, effort=120) for seq in (1, 2))
    outcomes = {
        m.id: MilestoneDecompositionOutcome(
            milestone=m,
            tasks=(_task(m, "T1", "Tổng kết và tự đánh giá", 1),),
            dependencies=(),
            prompt_tokens=0,
            completion_tokens=0,
            thinking_tokens=0,
            attempts_used=1,
        )
        for m in (first, second)
    }
    result = reconcile_milestone_proposals([first, second], outcomes)

    assert [t["title"] for t in result.tasks] == [
        "Tổng kết và tự đánh giá",
        "Tổng kết và tự đánh giá (Cột mốc 2)",
    ]
    assert validate_task_coverage(result.tasks, [first, second]) == []


def test_duplicate_suffix_follows_english_milestone_language() -> None:
    roadmap_id = uuid7()
    first, second = (_milestone(roadmap_id, seq, outcomes=1, effort=120) for seq in (1, 2))
    first, second = (
        replace(m, title=f"Ownership {m.sequence_order}", description="Borrowing basics")
        for m in (first, second)
    )
    outcomes = {
        m.id: MilestoneDecompositionOutcome(
            milestone=m,
            tasks=(_task(m, "T1", "Review and self-assess", 1),),
            dependencies=(),
            prompt_tokens=0,
            completion_tokens=0,
            thinking_tokens=0,
            attempts_used=1,
        )
        for m in (first, second)
    }
    result = reconcile_milestone_proposals([first, second], outcomes)

    assert [t["title"] for t in result.tasks] == [
        "Review and self-assess",
        "Review and self-assess (Milestone 2)",
    ]
