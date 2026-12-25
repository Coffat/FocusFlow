"""EXP-19 (24/12/2026): 75–90 minute tasks for learners whose sessions are 60 minutes."""

from datetime import date, time
from typing import Any

import pytest

from src.planning.application.services.milestone_scoped_decomposer import _fit_budget_to_session
from src.planning.domain.services.spatio_temporal_engine import SpatioTemporalRuleEngine
from src.planning.domain.services.task_duration_fitter import round_durations_to_half_hours
from src.planning.domain.services.validation_types import (
    AvailabilityConfigurationDTO,
    AvailabilitySlotDTO,
)


@pytest.mark.parametrize(("preferred", "effort"), [(60, 600), (45, 600), (90, 900), (120, 720)])
def test_sizing_hint_fits_one_learner_session(preferred: int, effort: int) -> None:
    budget: dict[str, Any] = {
        "recommended_task_count_range": {"min_tasks": 5, "max_tasks": 7},
        "recommended_minutes_per_task": 90,
    }

    _fit_budget_to_session(budget, effort, preferred)

    max_tasks = budget["recommended_task_count_range"]["max_tasks"]
    assert effort / max_tasks <= max(45, preferred)
    assert budget["recommended_minutes_per_task"] <= max(45, preferred)


def test_whole_task_moves_to_a_day_it_fits_instead_of_being_split() -> None:
    """Pilot D11: 60-minute tasks were halved across days although whole free hours remained."""
    slots = [("tuesday", "20:00", "21:00"), ("thursday", "20:00", "21:00")]
    slots.append(("saturday", "09:00", "11:00"))
    availability = AvailabilityConfigurationDTO(
        mode="MODE_B",
        weekly_commitment_minutes=240,
        availability_slots=tuple(
            AvailabilitySlotDTO(
                day_of_week=day,
                start_time=time.fromisoformat(start),
                end_time=time.fromisoformat(end),
            )
            for day, start, end in slots
        ),
    )
    minutes = [60, 45, 60, 60, 60, 60, 60, 60, 60, 30]
    tasks = [
        {"task_id": f"t{i}", "title": f"Task {i}", "estimated_minutes": m, "task_order": i}
        for i, m in enumerate(minutes)
    ]
    placed, blocks = SpatioTemporalRuleEngine.allocate_task_sessions(
        tasks,
        availability,
        start_date=date(2026, 12, 14),
        target_date=date(2027, 1, 4),
        preferred_session_minutes=60,
    )
    assert all(t["scheduled_date"] for t in placed)
    assert SpatioTemporalRuleEngine._count_cross_day_splits(blocks)[0] == 0


def test_half_hour_durations_schedule_what_45_minute_tasks_leave_out() -> None:
    """Pilot D12: 45-minute tasks in 60-minute days pushed the last project past the deadline."""
    availability = AvailabilityConfigurationDTO(
        mode="MODE_A",
        default_daily_quota_minutes=60,
        daily_quota_minutes={"saturday": 90, "sunday": 0},
    )
    tasks = [
        {
            "task_id": f"t{i}",
            "milestone_id": f"m{i // 4}",
            "title": f"Task {i}",
            "estimated_minutes": minutes,
            "task_order": i,
        }
        for i, minutes in enumerate([45, 45, 45, 45, 45, 45, 45, 45, 45, 45, 90, 45])
    ]

    def unscheduled(items: list[dict[str, Any]]) -> int:
        result = SpatioTemporalRuleEngine.allocate_task_sessions_with_diagnostics(
            items,
            availability,
            start_date=date(2026, 12, 14),
            target_date=date(2026, 12, 26),
            dependencies=[
                {"predecessor_id": f"t{i}", "successor_id": f"t{i + 1}"}
                for i in range(len(items) - 1)
            ],
            preferred_session_minutes=45,
        )
        return len(result.unscheduled_diagnostics)

    rounded = round_durations_to_half_hours(tasks, fixed_task_ids={"t0"})

    assert unscheduled(tasks) > 0
    assert unscheduled(rounded) == 0
    assert rounded[0]["estimated_minutes"] == 45
    assert sum(t["estimated_minutes"] for t in rounded) == sum(
        t["estimated_minutes"] for t in tasks
    )
