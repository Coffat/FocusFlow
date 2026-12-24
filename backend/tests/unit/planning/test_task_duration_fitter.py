"""45-minute tasks must not block learners whose usual window is 30 minutes (EXP-20 D15)."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from uuid6 import uuid7

from src.planning.application.services.milestone_scoped_decomposer import (
    MilestoneScopedTaskDecomposer,
)
from src.planning.domain.models.milestone import Milestone, MilestoneStatus
from src.planning.domain.models.roadmap import Roadmap, RoadmapStatus
from src.planning.domain.services.spatio_temporal_engine import SpatioTemporalRuleEngine
from src.planning.domain.services.task_duration_fitter import fit_task_durations_to_window
from src.planning.domain.services.validation_types import (
    AvailabilityConfigurationDTO,
    AvailabilitySlotDTO,
)
from src.shared_kernel.application.llm_port import LLMGenerationResult

MONDAY = date(2026, 12, 14)
TARGET = date(2027, 4, 5)
COMMUTER = AvailabilityConfigurationDTO(
    mode="MODE_B",
    availability_slots=(
        *(
            AvailabilitySlotDTO(day, start, end)
            for day in ("monday", "tuesday", "wednesday", "thursday", "friday")
            for start, end in (("07:30", "08:00"), ("21:00", "21:30"))
        ),
        AvailabilitySlotDTO("saturday", "09:00", "11:00"),
    ),
)


def _tasks(minutes: list[int], milestone: str = "M1") -> list[dict[str, Any]]:
    return [
        {
            "task_id": f"T{i}",
            "title": f"Bài {i}",
            "estimated_minutes": m,
            "milestone_id": milestone,
            "task_order": i,
        }
        for i, m in enumerate(minutes)
    ]


def _minutes(tasks: list[dict[str, Any]]) -> list[int]:
    return [t["estimated_minutes"] for t in tasks]


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ([45, 30, 45, 60], [30, 30, 60, 60]),
        ([45, 45, 45], [30, 60, 45]),
        ([50, 40, 30], [30, 60, 30]),
        ([105, 105], [90, 120]),
        ([30, 60, 120], [30, 60, 120]),
    ],
)
def test_moves_odd_minutes_within_the_milestone(before: list[int], after: list[int]) -> None:
    source = _tasks(before)
    assert _minutes(fit_task_durations_to_window(source, usual_window_minutes=30)) == after
    assert _minutes(source) == before


def test_never_moves_effort_between_milestones() -> None:
    tasks = _tasks([45, 30], "M1") + _tasks([45, 30], "M2")
    assert _minutes(fit_task_durations_to_window(tasks, usual_window_minutes=30)) == [
        45,
        30,
        45,
        30,
    ]


@pytest.mark.parametrize("window", [0, 45, 75, 120])
def test_leaves_durations_alone_when_the_window_is_not_short(window: int) -> None:
    tasks = fit_task_durations_to_window(_tasks([45, 45]), usual_window_minutes=window)
    assert _minutes(tasks) == [45, 45]


def test_usual_window_ignores_the_rare_long_day() -> None:
    window = SpatioTemporalRuleEngine.usual_longest_window_minutes(
        COMMUTER, start_date=MONDAY, target_date=TARGET
    )
    assert window == 30
    every_day = AvailabilityConfigurationDTO(mode="MODE_A", default_daily_quota_minutes=75)
    assert (
        SpatioTemporalRuleEngine.usual_longest_window_minutes(
            every_day, start_date=MONDAY, target_date=TARGET
        )
        == 75
    )
    assert (
        SpatioTemporalRuleEngine.usual_longest_window_minutes(
            COMMUTER, start_date=MONDAY, target_date=MONDAY - timedelta(days=1)
        )
        == 0
    )


def _unscheduled(tasks: list[dict[str, Any]]) -> int:
    result = SpatioTemporalRuleEngine.allocate_task_sessions_with_diagnostics(
        tasks,
        COMMUTER,
        start_date=MONDAY,
        target_date=TARGET,
        dependencies=[
            {"predecessor_id": f"T{i}", "successor_id": f"T{i + 1}", "is_mandatory": True}
            for i in range(len(tasks) - 1)
        ],
        preferred_session_minutes=25,
    )
    return len(result.unscheduled_diagnostics)


def test_chained_tasks_fit_short_weekday_windows() -> None:
    minutes = [45 if i % 7 == 3 else 30 for i in range(146)]
    tasks = _tasks(minutes)
    assert _unscheduled(tasks) > 0
    fitted = fit_task_durations_to_window(tasks, usual_window_minutes=30)
    assert sum(_minutes(fitted)) == sum(minutes)
    assert _unscheduled(fitted) == 0


async def test_decomposer_fits_durations_before_scheduling() -> None:
    now = datetime(2026, 12, 1, tzinfo=UTC)
    roadmap = Roadmap(
        id=uuid7(),
        goal_id=uuid7(),
        user_id=uuid7(),
        title="Lộ trình thử nghiệm",
        description="Học trong các khung giờ ngắn.",
        start_date=MONDAY,
        target_date=TARGET,
        status=RoadmapStatus.INITIALIZED,
        created_at=now,
        updated_at=now,
    )
    milestone = Milestone(
        id=uuid7(),
        roadmap_id=roadmap.id,
        sequence_order=1,
        title="Cột mốc 1",
        learning_outcomes=("Kết quả 1",),
        completion_criteria="Hoàn thành bài kiểm tra tổng hợp.",
        estimated_effort_minutes=120,
        required_concepts=(),
        status=MilestoneStatus.APPROVED,
        created_at=now,
        updated_at=now,
    )

    class _LLM:
        model_identifier = last_model_used = "stub"
        last_degraded_model_used = False

        async def generate_structured(self, **_: Any) -> LLMGenerationResult:
            return LLMGenerationResult(
                payload={
                    "tasks": [
                        {
                            "task_id": f"T{i}",
                            "milestone_id": str(milestone.id),
                            "title": f"Bài {i} về chủ đề riêng",
                            "description": "Thực hành theo hướng dẫn và ghi lại kết quả.",
                            "learning_objective": "Áp dụng được kiến thức vào bài tập cụ thể.",
                            "completion_criteria": "Hoàn thành 3 bài tập và viết báo cáo 300 từ.",
                            "task_type": kind,
                            "estimated_minutes": minutes,
                            "covered_outcome_ids": ["M1-O1"],
                            "concept_ids": [],
                            "resource_ids": [],
                        }
                        for i, (kind, minutes) in enumerate(
                            (("THEORY", 45), ("PRACTICE", 30), ("REVIEW", 45)), start=1
                        )
                    ],
                    "dependencies": [
                        {"predecessor_id": "T1", "successor_id": "T2", "is_mandatory": True},
                        {"predecessor_id": "T2", "successor_id": "T3", "is_mandatory": True},
                    ],
                },
                prompt_tokens=10,
                output_tokens=20,
                thinking_tokens=0,
                model_id="stub",
            )

    result = await MilestoneScopedTaskDecomposer(
        llm_provider=_LLM(),  # type: ignore[arg-type]
        enable_tier3_judge=False,
        user_id=roadmap.user_id,
    ).decompose_and_validate(
        goal=None,
        roadmap=roadmap,
        milestones=[milestone],
        availability=COMMUTER,
        learner_profile=None,
    )

    tasks = result.validated_proposal_data["tasks"]
    assert Counter(_minutes(tasks)) == Counter({30: 2, 60: 1})
    assert all(t["scheduled_date"] for t in tasks)
