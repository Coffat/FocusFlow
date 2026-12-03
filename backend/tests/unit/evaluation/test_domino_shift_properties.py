"""Property-based invariants for DominoShiftEngine (UC-22, FR-PAUSE-002, BUSR-07).

Example-based tests pin specific scenarios; these properties guard the rules that must hold for
*every* schedule, so a regression such as "lesson 5 pulled ahead of lesson 1" cannot slip back in.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from uuid import UUID

from hypothesis import given, settings
from hypothesis import strategies as st

from src.evaluation.public_api import (
    DominoAvailabilityInputDTO,
    DominoDependencyInputDTO,
    DominoShiftMode,
    DominoShiftRequestDTO,
    DominoShiftResultDTO,
    DominoTaskInputDTO,
    create_domino_shift_engine,
)

_BASE = date(2026, 6, 1)  # Monday
_MODES: tuple[DominoShiftMode, ...] = ("PAUSE", "EARLY_RESUME", "ON_TIME_RESUME", "LATE_RESUME")


@dataclass(frozen=True)
class _Scenario:
    request: DominoShiftRequestDTO
    cap: int


def _uuid(i: int) -> UUID:
    return UUID(int=i + 1)


@st.composite
def _scenarios(draw: st.DrawFn) -> _Scenario:
    n = draw(st.integers(min_value=1, max_value=12))
    offsets = sorted(draw(st.lists(st.integers(0, 20), min_size=n, max_size=n)))
    durations = draw(st.lists(st.integers(15, 120), min_size=n, max_size=n))
    cap = draw(st.integers(min_value=120, max_value=240))
    disabled = frozenset(draw(st.sets(st.integers(0, 6), max_size=2)))
    mode = draw(st.sampled_from(_MODES))
    pause_start_off = draw(st.integers(0, 10))
    pause_len = draw(st.integers(0, 6))
    pause_start = _BASE + timedelta(days=pause_start_off)
    pause_end = pause_start + timedelta(days=pause_len)
    if mode == "PAUSE":
        current = pause_start
    elif mode == "EARLY_RESUME":
        current = pause_start + timedelta(days=draw(st.integers(0, pause_len)))
    elif mode == "ON_TIME_RESUME":
        current = pause_end + timedelta(days=1)
    else:
        current = pause_end + timedelta(days=draw(st.integers(2, 6)))

    tasks = tuple(
        DominoTaskInputDTO(
            task_id=_uuid(i),
            title=f"Bai {i + 1}",
            status="TODO",
            scheduled_date=_BASE + timedelta(days=offsets[i]),
            scheduled_start=None,
            scheduled_end=None,
            estimated_minutes=durations[i],
        )
        for i in range(n)
    )
    edges: list[DominoDependencyInputDTO] = []
    if n >= 2:
        raw_edges = draw(
            st.lists(
                st.tuples(st.integers(0, n - 2), st.integers(1, n - 1)),
                max_size=n,
            )
        )
        for a, b in raw_edges:
            if a < b:
                edges.append(
                    DominoDependencyInputDTO(predecessor_id=_uuid(a), successor_id=_uuid(b))
                )
    request = DominoShiftRequestDTO(
        mode=mode,
        pause_start_date=pause_start,
        pause_end_date=pause_end,
        current_local_date=current,
        target_date=None,
        tasks=tasks,
        blocks=(),
        dependencies=tuple(edges),
        availability=DominoAvailabilityInputDTO(
            mode="MODE_A",
            default_daily_quota_minutes=cap,
            disabled_weekdays=disabled,
        ),
        horizon_days=120,
    )
    return _Scenario(request=request, cap=cap)


def _new_dates(result: DominoShiftResultDTO) -> dict[UUID, date]:
    return {tp.task_id: tp.new_date for tp in result.shifted_tasks}


def _eligible(req: DominoShiftRequestDTO) -> list[DominoTaskInputDTO]:
    return [
        t
        for t in req.tasks
        if t.scheduled_date is not None and t.scheduled_date >= req.pause_start_date
    ]


@settings(max_examples=150, derandomize=True, deadline=None)
@given(_scenarios())
def test_shift_never_inverts_original_order(scenario: _Scenario) -> None:
    res = create_domino_shift_engine().compute_shift(scenario.request)
    if res.status == "INVALID":
        return
    new = _new_dates(res)
    eligible = _eligible(scenario.request)
    for earlier, later in zip(eligible, eligible[1:], strict=False):
        assert earlier.scheduled_date is not None and later.scheduled_date is not None
        if earlier.scheduled_date < later.scheduled_date:
            assert new[earlier.task_id] <= new[later.task_id], (
                f"{earlier.title} -> {new[earlier.task_id]} lands after "
                f"{later.title} -> {new[later.task_id]}"
            )


@settings(max_examples=150, derandomize=True, deadline=None)
@given(_scenarios())
def test_shift_respects_capacity_disabled_days_pause_and_direction(scenario: _Scenario) -> None:
    req = scenario.request
    res = create_domino_shift_engine().compute_shift(req)
    if res.status == "INVALID":
        return
    new = _new_dates(res)
    minutes_by_day: dict[date, int] = defaultdict(int)
    by_id = {t.task_id: t for t in req.tasks}
    for task in _eligible(req):
        placed = new[task.task_id]
        assert task.scheduled_date is not None
        minutes_by_day[placed] += task.estimated_minutes
        if task.task_id in new and placed != task.scheduled_date:
            assert placed.weekday() not in req.availability.disabled_weekdays
        if req.mode == "PAUSE":
            assert not (req.pause_start_date <= placed <= req.pause_end_date)
        if req.mode != "EARLY_RESUME":
            assert placed >= task.scheduled_date
    for day, used in minutes_by_day.items():
        moved_here = any(
            new[t.task_id] == day and new[t.task_id] != by_id[t.task_id].scheduled_date
            for t in _eligible(req)
        )
        if moved_here:
            assert used <= scenario.cap


@settings(max_examples=150, derandomize=True, deadline=None)
@given(_scenarios())
def test_shift_respects_dependencies_and_is_deterministic(scenario: _Scenario) -> None:
    engine = create_domino_shift_engine()
    first = engine.compute_shift(scenario.request)
    second = engine.compute_shift(scenario.request)
    assert first == second
    if first.status == "INVALID":
        return
    new = _new_dates(first)
    for dep in scenario.request.dependencies:
        if dep.predecessor_id in new and dep.successor_id in new:
            assert new[dep.predecessor_id] <= new[dep.successor_id]
