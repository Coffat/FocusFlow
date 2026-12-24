"""Effort budgets and the solver must agree on rest days (UAT round 1: P22 8/259, P29 36/245)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest

from src.planning.domain.services.milestone_effort_allocator import MilestoneEffortAllocator
from src.planning.domain.services.spatio_temporal_engine import (
    SpatioTemporalRuleEngine,
    plan_rest_days,
)
from src.planning.domain.services.validation_types import (
    AvailabilityConfigurationDTO,
    AvailabilitySlotDTO,
)

MONDAY = date(2027, 1, 4)
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def _days(minutes: list[int]) -> dict[date, int]:
    return {MONDAY + timedelta(days=i): m for i, m in enumerate(minutes)}


def test_rests_on_the_cheapest_day_not_the_roomy_saturday() -> None:
    rest = plan_rest_days(
        _days([90, 90, 60, 90, 90, 150, 0]), busy_days=set(), max_consecutive_study_days=5
    )
    assert rest == {MONDAY + timedelta(days=2)}


def test_no_rest_day_needed_when_free_days_already_break_the_streak() -> None:
    minutes = _days([60, 60, 60, 60, 60, 0, 0] * 3)
    assert plan_rest_days(minutes, busy_days=set(), max_consecutive_study_days=5) == set()


def test_days_with_other_sessions_count_towards_the_streak() -> None:
    busy = {MONDAY + timedelta(days=i) for i in range(5)}
    rest = plan_rest_days(_days([30] * 7), busy_days=busy, max_consecutive_study_days=5)
    assert MONDAY + timedelta(days=5) in rest
    assert not rest & busy


def _fill(budget: int, sizes: tuple[int, ...]) -> list[dict[str, Any]]:
    tasks: list[dict[str, Any]] = []
    total = 0
    while total + (size := sizes[len(tasks) % len(sizes)]) <= budget:
        i = len(tasks)
        tasks.append(
            {"task_id": f"T{i}", "title": f"Bài {i}", "estimated_minutes": size, "task_order": i}
        )
        total += size
    return tasks


def _mode_a(*minutes: int) -> AvailabilityConfigurationDTO:
    return AvailabilityConfigurationDTO(
        mode="MODE_A", daily_quota_minutes=dict(zip(WEEKDAYS, minutes, strict=True))
    )


@pytest.mark.parametrize(
    ("availability", "sizes"),
    [
        pytest.param(_mode_a(*[120] * 7), (30, 45, 60, 45), id="every-day-2h"),
        pytest.param(
            AvailabilityConfigurationDTO(
                mode="MODE_B",
                availability_slots=tuple(
                    AvailabilitySlotDTO(day, "19:00", "21:00") for day in WEEKDAYS
                ),
            ),
            (30, 45, 60, 45),
            id="every-evening-slot",
        ),
        pytest.param(_mode_a(90, 90, 90, 90, 90, 150, 0), (60, 90, 120), id="mon-sat"),
        pytest.param(_mode_a(60, 60, 60, 60, 60, 180, 0), (60, 90, 120), id="long-saturday"),
        pytest.param(_mode_a(50, 50, 50, 50, 50, 75, 35), (30,), id="short-sessions"),
    ],
)
def test_a_full_budget_roadmap_is_scheduled_completely(
    availability: AvailabilityConfigurationDTO, sizes: tuple[int, ...]
) -> None:
    target = MONDAY + timedelta(days=105)
    p_hard, _ = SpatioTemporalRuleEngine.calculate_hard_packable_capacity(
        availability, start_date=MONDAY, target_date=target, max_consecutive_study_days=5
    )
    # An over-ambitious AI estimate is scaled down to the soft target, as in milestone generation.
    allocation = MilestoneEffortAllocator.allocate(
        [
            {
                "sequence_order": 1,
                "title": "Nền tảng",
                "learning_outcomes": ["Nắm kiến thức nền"],
                "estimated_effort_minutes": p_hard,
            }
        ],
        hard_packable_capacity_minutes=p_hard,
        start_date=MONDAY,
        target_date=target,
        availability=availability,
        max_consecutive_study_days=5,
    )
    assert allocation.soft_target_capacity_minutes is not None
    tasks = _fill(allocation.soft_target_capacity_minutes, sizes)
    result = SpatioTemporalRuleEngine.allocate_task_sessions_with_diagnostics(
        tasks,
        availability,
        start_date=MONDAY,
        target_date=target,
        dependencies=[
            {"predecessor_id": f"T{i}", "successor_id": f"T{i + 1}", "is_mandatory": True}
            for i in range(len(tasks) - 1)
        ],
        preferred_session_minutes=60,
    )

    assert [d.task_id for d in result.unscheduled_diagnostics] == []
    assert result.feasibility_verdict == "VERIFIED_FEASIBLE"
    assert SpatioTemporalRuleEngine._max_consecutive_study_days(result.schedule_blocks) <= 5


def test_suggested_deadline_accounts_for_rest_days() -> None:
    availability = _mode_a(*[60] * 7)
    options = {
        limit: MilestoneEffortAllocator._estimate_adjustment_options(
            hard_packable_capacity_minutes=60,
            soft_target_capacity_minutes=30,
            minimum_defensible_total_minutes=600,
            estimated_total_minutes=600,
            llm_estimated_total_minutes=600,
            start_date=MONDAY,
            target_date=MONDAY,
            availability=availability,
            max_consecutive_study_days=limit,
        )["estimated_earliest_target_date_range"]["min_date"]
        for limit in (None, 5)
    }
    assert options[None] == (MONDAY + timedelta(days=9)).isoformat()
    assert options[5] > options[None]
