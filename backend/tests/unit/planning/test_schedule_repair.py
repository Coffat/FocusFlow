"""Rescheduling must move only what has to move and respect the learner's weekly commitment."""

import random
from collections import Counter
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from src.planning.domain.services.schedule_repair import (
    ScheduleRepairResult,
    next_quarter_hour,
    repair_schedule,
    weekly_commitment_warnings,
)
from src.planning.domain.services.spatio_temporal_engine import (
    SpatioTemporalRuleEngine,
    pace_adjusted_effort,
)
from src.planning.domain.services.validation_types import (
    WEEKDAY_NAMES,
    AvailabilityConfigurationDTO,
    ScheduleAllocationResult,
)
from src.shared_kernel.domain.study_preferences import StudyPreferences, StudyWindow

TZ = "Asia/Ho_Chi_Minh"
MONDAY = date(2027, 1, 4)
EVENING = (19 * 60, 21 * 60 + 30)
WEEK: dict[int, tuple[int, int]] = {
    0: EVENING,
    1: EVENING,
    2: EVENING,
    3: EVENING,
    4: (19 * 60 + 30, 21 * 60 + 30),
    5: (8 * 60 + 30, 11 * 60 + 30),
    6: (9 * 60, 12 * 60),
}


def _availability(
    week: dict[int, tuple[int, int]] | None = None,
    commitment: int | None = 480,
    not_before: datetime | None = None,
) -> AvailabilityConfigurationDTO:
    days = WEEK if week is None else week
    return AvailabilityConfigurationDTO(
        mode="MODE_A",
        daily_quota_minutes={
            WEEKDAY_NAMES[d]: (days[d][1] - days[d][0] if d in days else 0) for d in range(7)
        },
        disabled_weekdays=frozenset(WEEKDAY_NAMES[d] for d in range(7) if d not in days),
        timezone=TZ,
        preferences=StudyPreferences(tuple(StudyWindow(d, s, e) for d, (s, e) in days.items())),
        weekly_commitment_minutes=commitment,
        not_before=not_before,
    )


def _tasks(count: int, minutes: int = 90) -> list[dict[str, Any]]:
    return [
        {"task_id": f"t{i:02}", "milestone_id": "m", "task_order": i, "estimated_minutes": minutes}
        for i in range(count)
    ]


def _chain(count: int) -> list[dict[str, Any]]:
    return [
        {"predecessor_id": f"t{i:02}", "successor_id": f"t{i + 1:02}"} for i in range(count - 1)
    ]


def _plan(
    tasks: list[dict[str, Any]],
    availability: AvailabilityConfigurationDTO,
    *,
    weeks: int,
    start: date = MONDAY,
    chain: bool = True,
) -> ScheduleAllocationResult:
    return SpatioTemporalRuleEngine.allocate_task_sessions_with_diagnostics(
        tasks,
        availability,
        start_date=start,
        target_date=start + timedelta(days=7 * weeks - 1),
        dependencies=_chain(len(tasks)) if chain else [],
        preferred_session_minutes=60,
    )


def _current(plan: ScheduleAllocationResult) -> list[dict[str, Any]]:
    return [
        {
            **t,
            "pinned_schedule_blocks": [
                b for b in plan.schedule_blocks if b["task_id"] == t["task_id"]
            ],
        }
        for t in plan.tasks
    ]


def _repair(
    tasks: list[dict[str, Any]],
    availability: AvailabilityConfigurationDTO,
    *,
    weeks: int,
    start: date = MONDAY,
    existing: list[dict[str, Any]] | None = None,
    protected: Iterable[str] = (),
) -> ScheduleRepairResult:
    result = repair_schedule(
        tasks,
        availability,
        start_date=start,
        target_date=MONDAY + timedelta(days=7 * weeks - 1),
        dependencies=_chain(len(tasks)),
        existing_tasks=existing,
        milestone_order_map=None,
        preferred_session_minutes=60,
        protected_ids=set(protected),
    )
    assert result is not None
    return result


def _per_week(blocks: Iterable[dict[str, Any]]) -> dict[date, int]:
    totals: Counter[date] = Counter()
    for b in blocks:
        day = date.fromisoformat(b["block_date"])
        totals[day - timedelta(days=day.weekday())] += b["scheduled_duration_minutes"]
    return dict(totals)


def _assert_valid(
    result: ScheduleAllocationResult, week: dict[int, tuple[int, int]], count: int
) -> None:
    spans = []
    for b in result.schedule_blocks:
        start = datetime.fromisoformat(b["scheduled_start"])
        end = datetime.fromisoformat(b["scheduled_end"])
        window = week[start.weekday()]
        assert window[0] <= start.hour * 60 + start.minute
        assert end.hour * 60 + end.minute <= window[1]
        spans.append((start, end))
    spans.sort()
    assert all(a[1] <= b[0] for a, b in zip(spans, spans[1:], strict=False))
    by_id = {t["task_id"]: t for t in result.tasks}
    for dep in _chain(count):
        before, after = by_id.get(dep["predecessor_id"]), by_id.get(dep["successor_id"])
        if before and after:
            assert datetime.fromisoformat(before["scheduled_end"]) <= datetime.fromisoformat(
                after["scheduled_start"]
            )


def test_weeks_stay_within_commitment_even_when_more_time_is_free() -> None:
    plan = _plan(_tasks(30), _availability(), weeks=8)
    assert not plan.unscheduled_diagnostics
    assert max(_per_week(plan.schedule_blocks).values()) <= 480
    _assert_valid(plan, WEEK, 30)


def test_commitment_is_exceeded_only_to_meet_deadline_and_is_reported() -> None:
    plan = _plan(_tasks(22), _availability(), weeks=3)  # 33 h in 3 weeks > 24 h committed
    assert not plan.unscheduled_diagnostics
    peak = max(_per_week(plan.schedule_blocks).values())
    assert 480 < peak <= 720
    (warning,) = weekly_commitment_warnings(plan.schedule_blocks, 480)
    assert "8 giờ/tuần" in warning


def test_no_warning_within_commitment_or_without_one() -> None:
    blocks = [{"block_date": "2027-01-04", "scheduled_duration_minutes": 480}]
    assert weekly_commitment_warnings(blocks, 480) == []
    assert weekly_commitment_warnings(blocks, None) == []


def test_nothing_is_placed_in_time_already_gone() -> None:
    now = datetime(2027, 1, 4, 19, 50, tzinfo=ZoneInfo(TZ))
    plan = _plan(_tasks(3, 60), _availability(not_before=next_quarter_hour(now)), weeks=2)
    first = min(datetime.fromisoformat(b["scheduled_start"]) for b in plan.schedule_blocks)
    assert first >= datetime(2027, 1, 4, 20, 0, tzinfo=ZoneInfo(TZ))


def test_next_quarter_hour_rounds_up() -> None:
    base = datetime(2027, 1, 4, 20, 0, tzinfo=ZoneInfo(TZ))
    assert next_quarter_hour(base) == base
    assert next_quarter_hour(base + timedelta(seconds=1)) == base + timedelta(minutes=15)
    assert next_quarter_hour(base + timedelta(minutes=1)) == base + timedelta(minutes=15)


@pytest.mark.parametrize("week", [WEEK, WEEK | {5: (510, 1020)}], ids=["unchanged", "more_time"])
def test_nothing_moves_when_every_session_still_fits(week: dict[int, tuple[int, int]]) -> None:
    plan = _plan(_tasks(30), _availability(), weeks=8)
    result = _repair(_current(plan), _availability(week), weeks=8)
    assert result.move_reasons == {}
    assert result.allocation.schedule_blocks == plan.schedule_blocks


def test_one_busy_day_leaves_earlier_sessions_alone() -> None:
    plan = _plan(_tasks(30), _availability(), weeks=8)
    busy_day = plan.schedule_blocks[12]["block_date"]
    busy = [
        {
            "scheduled_date": busy_day,
            "scheduled_start": f"{busy_day}T07:00:00+07:00",
            "scheduled_end": f"{busy_day}T22:00:00+07:00",
            "estimated_minutes": 900,
            "status": "TODO",
        }
    ]
    result = _repair(_current(plan), _availability(), weeks=8, existing=busy)
    assert 0 < len(result.move_reasons) < 15
    assert all(b["block_date"] != busy_day for b in result.allocation.schedule_blocks)
    before = [b for b in plan.schedule_blocks if b["block_date"] < busy_day]
    assert result.allocation.schedule_blocks[: len(before)] == before
    _assert_valid(result.allocation, WEEK, 30)


def test_missed_session_is_recovered_without_reshuffling_the_roadmap() -> None:
    plan = _plan(_tasks(30), _availability(), weeks=8)
    items = _current(plan)
    late = items[4]
    today = date.fromisoformat(items[5]["scheduled_date"])
    pending = [
        {**late, "scheduled_date": None, "scheduled_start": None, "scheduled_end": None},
        *items[5:],
    ]
    pending[0].pop("pinned_schedule_blocks")
    result = _repair(pending, _availability(), weeks=8, start=today)
    assert result.move_reasons["t04"] == "OVERDUE_OR_UNSCHEDULED"
    assert len(result.move_reasons) < 15
    _assert_valid(result.allocation, WEEK, 30)


def test_protected_session_never_moves() -> None:
    plan = _plan(_tasks(12), _availability(), weeks=6)
    items = _current(plan)
    saturday = next(t for t in items if date.fromisoformat(t["scheduled_date"]).weekday() == 5)
    result = _repair(
        items,
        _availability({d: w for d, w in WEEK.items() if d != 5}),
        weeks=6,
        protected=[saturday["task_id"]],
    )
    assert saturday["task_id"] not in result.move_reasons


def test_returns_none_when_time_left_cannot_hold_the_roadmap() -> None:
    plan = _plan(_tasks(30), _availability(), weeks=8)
    assert (
        repair_schedule(
            _current(plan),
            _availability({5: (510, 570)}),
            start_date=MONDAY,
            target_date=MONDAY + timedelta(days=55),
            dependencies=_chain(30),
            existing_tasks=None,
            milestone_order_map=None,
            preferred_session_minutes=60,
            protected_ids=set(),
        )
        is None
    )


@pytest.mark.parametrize("seed", range(25))
def test_random_availability_changes_keep_every_hard_rule(seed: int) -> None:
    rng = random.Random(seed)
    tasks = _tasks(20)
    for t in tasks:
        t["estimated_minutes"] = rng.choice((45, 60, 75, 90, 120))
    plan = _plan(tasks, _availability(), weeks=8)
    week = dict(WEEK)
    for day in rng.sample(range(7), 2):
        if rng.random() < 0.5:
            del week[day]
        else:
            start = rng.randrange(7 * 60, 19 * 60, 30)
            week[day] = (start, start + 150)
    result = _repair(_current(plan), _availability(week), weeks=8)
    _assert_valid(result.allocation, week, 20)
    assert max(_per_week(result.allocation.schedule_blocks).values()) <= 480
    done: Counter[str] = Counter()
    for b in result.allocation.schedule_blocks:
        done[b["task_id"]] += b["scheduled_duration_minutes"]
    assert done == {t["task_id"]: t["estimated_minutes"] for t in tasks}


@pytest.mark.parametrize("beta", [0.7, 0.9, 1.0, 1.1, 1.35, 1.8, 2.0])
def test_pace_adjusted_budget_returns_to_the_approved_effort(beta: float) -> None:
    for effort in (240, 360, 390, 480):
        stretched = pace_adjusted_effort(effort, beta) * max(0.7, min(1.8, beta))
        assert abs(stretched - effort) <= 5
