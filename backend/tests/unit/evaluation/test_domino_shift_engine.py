"""Comprehensive unit tests for DominoShiftEngine (Component 1 — UC-22 / BUSR-07)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from src.evaluation.public_api import (
    DominoAvailabilityInputDTO,
    DominoBlockInputDTO,
    DominoDependencyInputDTO,
    DominoOccupiedIntervalDTO,
    DominoShiftRequestDTO,
    DominoSlotSearchRequestDTO,
    DominoSlotWindowDTO,
    DominoTaskInputDTO,
    create_domino_shift_engine,
)


def _local_utc(d: date, hour: int, minute: int = 0, tz_name: str = "Asia/Ho_Chi_Minh") -> datetime:
    return datetime(d.year, d.month, d.day, hour, minute, tzinfo=ZoneInfo(tz_name)).astimezone(UTC)


def _make_task(
    *,
    title: str,
    scheduled_date: date | None,
    estimated_minutes: int = 60,
    status: str = "TODO",
    scheduled_start: datetime | None = None,
    scheduled_end: datetime | None = None,
    task_id: UUID | None = None,
) -> DominoTaskInputDTO:
    return DominoTaskInputDTO(
        task_id=task_id or uuid4(),
        title=title,
        status=status,
        scheduled_date=scheduled_date,
        scheduled_start=scheduled_start,
        scheduled_end=scheduled_end,
        estimated_minutes=estimated_minutes,
    )


def _make_block(
    *,
    task_id: UUID,
    block_date: date,
    duration: int = 60,
    sequence_in_task: int = 1,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    is_protected: bool = False,
    status: str = "PLANNED",
    block_id: UUID | None = None,
) -> DominoBlockInputDTO:
    return DominoBlockInputDTO(
        block_id=block_id or uuid4(),
        task_id=task_id,
        sequence_in_task=sequence_in_task,
        block_date=block_date,
        start_time=start_time,
        end_time=end_time,
        scheduled_duration_minutes=duration,
        is_protected=is_protected,
        status=status,
    )


def test_lazy_factory_instantiates_domino_shift_engine() -> None:
    engine = create_domino_shift_engine()
    req = DominoShiftRequestDTO(
        mode="PAUSE",
        pause_start_date=date(2026, 5, 4),
        pause_end_date=date(2026, 5, 5),
        current_local_date=date(2026, 5, 4),
        target_date=date(2026, 5, 30),
        tasks=(),
        blocks=(),
        dependencies=(),
        availability=DominoAvailabilityInputDTO(),
    )
    res = engine.compute_shift(req)
    assert res.status == "VALID"
    assert res.shifted_blocks == ()
    assert res.shifted_tasks == ()
    assert res.total_shifted_minutes == 0
    assert res.available_days_shifted == 0


def test_mode_a_pause_skips_disabled_weekdays_and_respects_workload_cap_and_occupied() -> None:
    # Mon 2026-05-04 .. Wed 2026-05-06 paused -> anchor Thu 2026-05-07
    # Sat (5) & Sun (6) disabled; daily quota = 120, daily_workload_cap = 90 -> effective cap 90m
    # Another roadmap occupies 60m on Thu 2026-05-07 -> only 30m left on Thu, so 60m tasks skip Thu -> Fri 2026-05-08, Mon 2026-05-11
    engine = create_domino_shift_engine()
    t1 = _make_task(title="Task 1", scheduled_date=date(2026, 5, 4), estimated_minutes=60)
    t2 = _make_task(title="Task 2", scheduled_date=date(2026, 5, 5), estimated_minutes=60)
    b1 = _make_block(task_id=t1.task_id, block_date=date(2026, 5, 4), duration=60)
    b2 = _make_block(task_id=t2.task_id, block_date=date(2026, 5, 5), duration=60)

    req = DominoShiftRequestDTO(
        mode="PAUSE",
        pause_start_date=date(2026, 5, 4),
        pause_end_date=date(2026, 5, 6),
        current_local_date=date(2026, 5, 4),
        target_date=date(2026, 5, 10),
        tasks=(t1, t2),
        blocks=(b1, b2),
        dependencies=(),
        availability=DominoAvailabilityInputDTO(
            mode="MODE_A",
            default_daily_quota_minutes=120,
            daily_workload_cap_minutes=90,
            disabled_weekdays=frozenset({5, 6}),
        ),
        occupied_intervals=(
            DominoOccupiedIntervalDTO(
                block_date=date(2026, 5, 7),
                start_minute=None,
                end_minute=None,
                duration_minutes=60,
                source="OTHER_ROADMAP",
            ),
        ),
    )

    res = engine.compute_shift(req)
    assert res.status == "VALID"
    by_block = {bp.block_id: bp for bp in res.shifted_blocks}
    assert by_block[b1.block_id].new_date == date(2026, 5, 8)  # Fri (Thu only had 30m left)
    assert by_block[b2.block_id].new_date == date(
        2026, 5, 11
    )  # Mon (Fri capped at 90m, Sat/Sun disabled)
    assert res.total_shifted_minutes == 120
    assert res.projected_end_date == date(2026, 5, 11)
    assert res.deadline_exceeded is True
    # Mon May 4 -> Fri May 8: Mon, Tue, Wed, Thu = 4 available days; Tue May 5 -> Mon May 11: Tue, Wed, Thu, Fri = 4 available days
    assert res.available_days_shifted == 4


def test_mode_a_timed_block_avoids_occupied_interval_in_allowed_window() -> None:
    engine = create_domino_shift_engine()
    d_pause = date(2026, 5, 4)
    d_anchor = date(2026, 5, 5)
    t1 = _make_task(
        title="Timed Mode A",
        scheduled_date=d_pause,
        estimated_minutes=60,
        scheduled_start=_local_utc(d_pause, 9, 0),
        scheduled_end=_local_utc(d_pause, 10, 0),
    )
    b1 = _make_block(
        task_id=t1.task_id,
        block_date=d_pause,
        duration=60,
        start_time=_local_utc(d_pause, 9, 0),
        end_time=_local_utc(d_pause, 10, 0),
    )

    req = DominoShiftRequestDTO(
        mode="PAUSE",
        pause_start_date=d_pause,
        pause_end_date=d_pause,
        current_local_date=d_pause,
        target_date=date(2026, 5, 20),
        tasks=(t1,),
        blocks=(b1,),
        dependencies=(),
        availability=DominoAvailabilityInputDTO(
            mode="MODE_A",
            default_daily_quota_minutes=180,
            allowed_window_start_minute=9 * 60,
            allowed_window_end_minute=17 * 60,
        ),
        occupied_intervals=(
            DominoOccupiedIntervalDTO(
                block_date=d_anchor,
                start_minute=9 * 60,
                end_minute=10 * 60,
                duration_minutes=60,
                source="OTHER_ROADMAP",
            ),
        ),
    )

    res = engine.compute_shift(req)
    assert res.status == "VALID"
    bp = res.shifted_blocks[0]
    assert bp.new_date == d_anchor
    assert bp.new_start == _local_utc(d_anchor, 10, 0)
    assert bp.new_end == _local_utc(d_anchor, 11, 0)


def test_mode_b_pass1_prefers_zero_overflow_over_soft_overflow_and_supports_cross_midnight() -> (
    None
):
    # Mon May 4 paused; Tue May 5 (weekday=1) has 60m slot 20:00-21:00;
    # Wed May 6 (weekday=2) has cross-midnight 120m slot 23:00-01:00 (+1d).
    # Task is 75m -> Pass 1 MUST pick Wed May 6 23:00-00:15 (zero overflow) instead of soft-overflowing Tue!
    engine = create_domino_shift_engine()
    d_mon = date(2026, 5, 4)
    d_wed = date(2026, 5, 6)
    t1 = _make_task(
        title="Deep Work",
        scheduled_date=d_mon,
        estimated_minutes=75,
        scheduled_start=_local_utc(d_mon, 20, 0),
        scheduled_end=_local_utc(d_mon, 21, 15),
    )
    b1 = _make_block(
        task_id=t1.task_id,
        block_date=d_mon,
        duration=75,
        start_time=_local_utc(d_mon, 20, 0),
        end_time=_local_utc(d_mon, 21, 15),
    )

    req = DominoShiftRequestDTO(
        mode="PAUSE",
        pause_start_date=d_mon,
        pause_end_date=d_mon,
        current_local_date=d_mon,
        target_date=date(2026, 5, 20),
        tasks=(t1,),
        blocks=(b1,),
        dependencies=(),
        availability=DominoAvailabilityInputDTO(
            mode="MODE_B",
            slots_by_weekday={
                1: (DominoSlotWindowDTO(start_minute=20 * 60, end_minute=21 * 60),),
                2: (
                    DominoSlotWindowDTO(start_minute=23 * 60, end_minute=1 * 60, end_day_offset=1),
                ),
            },
        ),
    )

    res = engine.compute_shift(req)
    assert res.status == "VALID"
    assert res.soft_overflow_warnings == ()
    bp = res.shifted_blocks[0]
    assert bp.new_date == d_wed
    assert bp.new_start == _local_utc(d_wed, 23, 0)
    assert bp.new_end == _local_utc(date(2026, 5, 7), 0, 15)


def test_mode_b_pass2_soft_overflow_fallback_when_no_standard_slot_fits_in_horizon() -> None:
    # Every weekday only has 60m slot 20:00-21:00; task is 80m -> overflow = 20m <= 30m -> SOFT_OVERFLOW
    engine = create_domino_shift_engine()
    d_mon = date(2026, 5, 4)
    d_tue = date(2026, 5, 5)
    t1 = _make_task(
        title="Mock Practice",
        scheduled_date=d_mon,
        estimated_minutes=80,
        scheduled_start=_local_utc(d_mon, 20, 0),
        scheduled_end=_local_utc(d_mon, 21, 20),
    )
    b1 = _make_block(
        task_id=t1.task_id,
        block_date=d_mon,
        duration=80,
        start_time=_local_utc(d_mon, 20, 0),
        end_time=_local_utc(d_mon, 21, 20),
    )
    slots = {
        wd: (DominoSlotWindowDTO(start_minute=20 * 60, end_minute=21 * 60),) for wd in range(7)
    }

    req = DominoShiftRequestDTO(
        mode="PAUSE",
        pause_start_date=d_mon,
        pause_end_date=d_mon,
        current_local_date=d_mon,
        target_date=date(2026, 5, 20),
        tasks=(t1,),
        blocks=(b1,),
        dependencies=(),
        availability=DominoAvailabilityInputDTO(mode="MODE_B", slots_by_weekday=slots),
        horizon_days=14,
    )

    res = engine.compute_shift(req)
    assert res.status == "SOFT_OVERFLOW"
    assert len(res.soft_overflow_warnings) == 1
    warn = res.soft_overflow_warnings[0]
    assert warn.task_id == t1.task_id
    assert warn.overflow_minutes == 20
    assert warn.scheduled_date == d_tue
    assert warn.to_dict()["overflow_minutes"] == 20
    bp = res.shifted_blocks[0]
    assert bp.new_date == d_tue
    assert bp.new_start == _local_utc(d_tue, 20, 0)
    assert bp.new_end == _local_utc(d_tue, 21, 20)


def test_mode_b_hard_overflow_exceeds_30m_returns_invalid_no_slot_in_horizon() -> None:
    # Every weekday has 60m slot; task is 100m (overflow 40m > 30m) -> INVALID
    engine = create_domino_shift_engine()
    d_mon = date(2026, 5, 4)
    t1 = _make_task(
        title="Full Exam",
        scheduled_date=d_mon,
        estimated_minutes=100,
        scheduled_start=_local_utc(d_mon, 20, 0),
        scheduled_end=_local_utc(d_mon, 21, 40),
    )
    b1 = _make_block(
        task_id=t1.task_id,
        block_date=d_mon,
        duration=100,
        start_time=_local_utc(d_mon, 20, 0),
        end_time=_local_utc(d_mon, 21, 40),
    )
    slots = {
        wd: (DominoSlotWindowDTO(start_minute=20 * 60, end_minute=21 * 60),) for wd in range(7)
    }

    req = DominoShiftRequestDTO(
        mode="PAUSE",
        pause_start_date=d_mon,
        pause_end_date=d_mon,
        current_local_date=d_mon,
        target_date=date(2026, 5, 20),
        tasks=(t1,),
        blocks=(b1,),
        dependencies=(),
        availability=DominoAvailabilityInputDTO(mode="MODE_B", slots_by_weekday=slots),
        horizon_days=14,
    )

    res = engine.compute_shift(req)
    assert res.status == "INVALID"
    assert len(res.violations) == 1
    assert res.violations[0].rule_code == "NO_AVAILABLE_SLOT_IN_HORIZON"
    assert res.violations[0].to_dict()["rule_code"] == "NO_AVAILABLE_SLOT_IN_HORIZON"


def test_dag_ordering_preserved_and_cycle_detected() -> None:
    engine = create_domino_shift_engine()
    # Even though t_succ has an earlier original date than t_pred, DAG forces t_pred before t_succ
    t_pred = _make_task(title="Predecessor", scheduled_date=date(2026, 5, 5), estimated_minutes=60)
    t_succ = _make_task(title="Successor", scheduled_date=date(2026, 5, 4), estimated_minutes=60)

    req_valid = DominoShiftRequestDTO(
        mode="PAUSE",
        pause_start_date=date(2026, 5, 4),
        pause_end_date=date(2026, 5, 5),
        current_local_date=date(2026, 5, 4),
        target_date=date(2026, 5, 20),
        tasks=(t_pred, t_succ),
        blocks=(),
        dependencies=(
            DominoDependencyInputDTO(predecessor_id=t_pred.task_id, successor_id=t_succ.task_id),
        ),
        availability=DominoAvailabilityInputDTO(mode="MODE_A", default_daily_quota_minutes=60),
    )

    res = engine.compute_shift(req_valid)
    assert res.status == "VALID"
    by_task = {tp.task_id: tp for tp in res.shifted_tasks}
    assert by_task[t_pred.task_id].new_date == date(2026, 5, 6)
    assert by_task[t_succ.task_id].new_date == date(2026, 5, 7)

    # Now add reverse edge creating a cycle -> INVALID with DAG_CYCLE_DETECTED
    req_cycle = DominoShiftRequestDTO(
        mode="PAUSE",
        pause_start_date=date(2026, 5, 4),
        pause_end_date=date(2026, 5, 5),
        current_local_date=date(2026, 5, 4),
        target_date=date(2026, 5, 20),
        tasks=(t_pred, t_succ),
        blocks=(),
        dependencies=(
            DominoDependencyInputDTO(predecessor_id=t_pred.task_id, successor_id=t_succ.task_id),
            DominoDependencyInputDTO(predecessor_id=t_succ.task_id, successor_id=t_pred.task_id),
        ),
        availability=DominoAvailabilityInputDTO(mode="MODE_A", default_daily_quota_minutes=60),
    )
    res_cycle = engine.compute_shift(req_cycle)
    assert res_cycle.status == "INVALID"
    assert res_cycle.violations[0].rule_code == "DAG_CYCLE_DETECTED"


def test_scope_isolation_excludes_pre_pause_overdue_completed_and_backlog() -> None:
    engine = create_domino_shift_engine()
    t_overdue = _make_task(
        title="Pre-Pause Overdue", scheduled_date=date(2026, 5, 1), estimated_minutes=60
    )
    t_backlog = _make_task(title="Backlog Unscheduled", scheduled_date=None, estimated_minutes=60)
    t_done = _make_task(
        title="Completed Task",
        scheduled_date=date(2026, 5, 4),
        estimated_minutes=60,
        status="COMPLETED",
    )
    t_active = _make_task(
        title="Active In Pause", scheduled_date=date(2026, 5, 4), estimated_minutes=60
    )

    b_overdue = _make_block(task_id=t_overdue.task_id, block_date=date(2026, 5, 1), duration=60)
    b_done = _make_block(
        task_id=t_done.task_id, block_date=date(2026, 5, 4), duration=60, status="COMPLETED"
    )
    b_active = _make_block(task_id=t_active.task_id, block_date=date(2026, 5, 4), duration=60)

    req = DominoShiftRequestDTO(
        mode="PAUSE",
        pause_start_date=date(2026, 5, 4),
        pause_end_date=date(2026, 5, 5),
        current_local_date=date(2026, 5, 4),
        target_date=date(2026, 5, 20),
        tasks=(t_overdue, t_backlog, t_done, t_active),
        blocks=(b_overdue, b_done, b_active),
        dependencies=(),
        availability=DominoAvailabilityInputDTO(mode="MODE_A", default_daily_quota_minutes=120),
    )

    res = engine.compute_shift(req)
    assert res.status == "VALID"
    assert [bp.block_id for bp in res.shifted_blocks] == [b_active.block_id]
    assert [tp.task_id for tp in res.shifted_tasks] == [t_active.task_id]
    assert res.shifted_blocks[0].new_date == date(2026, 5, 6)
    assert res.total_shifted_minutes == 60


def test_protected_block_pinned_outside_pause_and_shifted_when_inside_pause_or_dag_pushed() -> None:
    engine = create_domino_shift_engine()
    # Pause May 4-5 (anchor May 6); quota = 60m/day
    # b_in_pause (protected, May 4) MUST shift -> recorded in protected_blocks_shifted
    # b_pinned (protected, May 6, independent) stays pinned on May 6 -> b_in_pause skips May 6 to May 7
    t_in_pause = _make_task(
        title="Protected In Pause", scheduled_date=date(2026, 5, 4), estimated_minutes=60
    )
    t_pinned = _make_task(
        title="Protected Outside Pause", scheduled_date=date(2026, 5, 6), estimated_minutes=60
    )
    b_in_pause = _make_block(
        task_id=t_in_pause.task_id, block_date=date(2026, 5, 4), duration=60, is_protected=True
    )
    b_pinned = _make_block(
        task_id=t_pinned.task_id, block_date=date(2026, 5, 6), duration=60, is_protected=True
    )

    req = DominoShiftRequestDTO(
        mode="PAUSE",
        pause_start_date=date(2026, 5, 4),
        pause_end_date=date(2026, 5, 5),
        current_local_date=date(2026, 5, 4),
        target_date=date(2026, 5, 20),
        tasks=(t_in_pause, t_pinned),
        blocks=(b_in_pause, b_pinned),
        dependencies=(),
        availability=DominoAvailabilityInputDTO(mode="MODE_A", default_daily_quota_minutes=60),
    )

    res = engine.compute_shift(req)
    assert res.status == "VALID"
    by_blk = {bp.block_id: bp for bp in res.shifted_blocks}
    assert by_blk[b_pinned.block_id].new_date == date(2026, 5, 6)
    assert by_blk[b_pinned.block_id].changed is False
    assert by_blk[b_in_pause.block_id].new_date == date(2026, 5, 7)
    assert by_blk[b_in_pause.block_id].changed is True
    assert res.protected_blocks_shifted == (b_in_pause.block_id,)

    # Now add DAG dependency: t_in_pause -> t_pinned!
    # Because May 6 only has 60m capacity, t_in_pause takes May 6 and forces t_pinned to unpin and shift to May 7!
    req_dag = DominoShiftRequestDTO(
        mode="PAUSE",
        pause_start_date=date(2026, 5, 4),
        pause_end_date=date(2026, 5, 5),
        current_local_date=date(2026, 5, 4),
        target_date=date(2026, 5, 20),
        tasks=(t_in_pause, t_pinned),
        blocks=(b_in_pause, b_pinned),
        dependencies=(
            DominoDependencyInputDTO(
                predecessor_id=t_in_pause.task_id,
                successor_id=t_pinned.task_id,
            ),
        ),
        availability=DominoAvailabilityInputDTO(mode="MODE_A", default_daily_quota_minutes=60),
    )

    res_dag = engine.compute_shift(req_dag)
    assert res_dag.status == "VALID"
    by_blk_dag = {bp.block_id: bp for bp in res_dag.shifted_blocks}
    assert by_blk_dag[b_in_pause.block_id].new_date == date(2026, 5, 6)
    assert by_blk_dag[b_pinned.block_id].new_date == date(2026, 5, 7)
    assert set(res_dag.protected_blocks_shifted) == {b_in_pause.block_id, b_pinned.block_id}


def test_multi_block_task_sync_ignores_completed_block_and_aggregates_planned_blocks() -> None:
    engine = create_domino_shift_engine()
    d_done = date(2026, 5, 1)
    d_p1 = date(2026, 5, 4)
    d_p2 = date(2026, 5, 5)
    d_target = date(2026, 5, 6)

    task = _make_task(
        title="Multi-Block Project",
        scheduled_date=d_done,
        estimated_minutes=180,
        scheduled_start=_local_utc(d_done, 9, 0),
        scheduled_end=_local_utc(d_done, 10, 0),
    )
    b1_done = _make_block(
        task_id=task.task_id,
        sequence_in_task=1,
        block_date=d_done,
        duration=60,
        start_time=_local_utc(d_done, 9, 0),
        end_time=_local_utc(d_done, 10, 0),
        status="COMPLETED",
    )
    b2_planned = _make_block(
        task_id=task.task_id,
        sequence_in_task=2,
        block_date=d_p1,
        duration=60,
        start_time=_local_utc(d_p1, 9, 0),
        end_time=_local_utc(d_p1, 10, 0),
        status="PLANNED",
    )
    b3_planned = _make_block(
        task_id=task.task_id,
        sequence_in_task=3,
        block_date=d_p2,
        duration=60,
        start_time=_local_utc(d_p2, 9, 0),
        end_time=_local_utc(d_p2, 10, 0),
        status="PLANNED",
    )

    slots = {wd: (DominoSlotWindowDTO(start_minute=9 * 60, end_minute=11 * 60),) for wd in range(7)}
    req = DominoShiftRequestDTO(
        mode="PAUSE",
        pause_start_date=d_p1,
        pause_end_date=d_p2,
        current_local_date=d_p1,
        target_date=date(2026, 5, 20),
        tasks=(task,),
        blocks=(b1_done, b2_planned, b3_planned),
        dependencies=(),
        availability=DominoAvailabilityInputDTO(mode="MODE_B", slots_by_weekday=slots),
    )

    res = engine.compute_shift(req)
    assert res.status == "VALID"
    assert len(res.shifted_blocks) == 2
    by_blk = {bp.block_id: bp for bp in res.shifted_blocks}
    assert by_blk[b2_planned.block_id].new_date == d_target
    assert by_blk[b2_planned.block_id].new_start == _local_utc(d_target, 9, 0)
    assert by_blk[b2_planned.block_id].new_end == _local_utc(d_target, 10, 0)
    assert by_blk[b3_planned.block_id].new_date == d_target
    assert by_blk[b3_planned.block_id].new_start == _local_utc(d_target, 10, 0)
    assert by_blk[b3_planned.block_id].new_end == _local_utc(d_target, 11, 0)

    # Aggregated task plan spans both same-day PLANNED blocks (09:00 -> 11:00 on May 6)
    assert len(res.shifted_tasks) == 1
    tp = res.shifted_tasks[0]
    assert tp.task_id == task.task_id
    assert tp.new_date == d_target
    assert tp.new_start == _local_utc(d_target, 9, 0)
    assert tp.new_end == _local_utc(d_target, 11, 0)
    assert tp.changed is True
    assert res.total_shifted_minutes == 120


def test_dst_spring_forward_and_fall_back_preserve_local_wall_clock_time() -> None:
    # America/New_York 2026:
    # - Spring forward: Sunday 2026-03-08 (EST UTC-5 -> EDT UTC-4)
    # - Fall back: Sunday 2026-11-01 (EDT UTC-4 -> EST UTC-5)
    engine = create_domino_shift_engine()
    ny_tz = ZoneInfo("America/New_York")
    slots = {wd: (DominoSlotWindowDTO(start_minute=9 * 60, end_minute=11 * 60),) for wd in range(7)}

    # Spring-forward check: pause 2026-03-07..2026-03-08 -> shifts to 2026-03-09 09:00-10:00 EDT (13:00-14:00 UTC)
    t_spring = _make_task(
        title="Spring DST Task",
        scheduled_date=date(2026, 3, 7),
        estimated_minutes=60,
        scheduled_start=_local_utc(date(2026, 3, 7), 9, 0, "America/New_York"),
        scheduled_end=_local_utc(date(2026, 3, 7), 10, 0, "America/New_York"),
    )
    b_spring = _make_block(
        task_id=t_spring.task_id,
        block_date=date(2026, 3, 7),
        duration=60,
        start_time=t_spring.scheduled_start,
        end_time=t_spring.scheduled_end,
    )
    res_spring = engine.compute_shift(
        DominoShiftRequestDTO(
            mode="PAUSE",
            pause_start_date=date(2026, 3, 7),
            pause_end_date=date(2026, 3, 8),
            current_local_date=date(2026, 3, 7),
            target_date=date(2026, 3, 30),
            tasks=(t_spring,),
            blocks=(b_spring,),
            dependencies=(),
            availability=DominoAvailabilityInputDTO(
                mode="MODE_B",
                timezone="America/New_York",
                slots_by_weekday=slots,
            ),
        )
    )
    assert res_spring.status == "VALID"
    bp_s = res_spring.shifted_blocks[0]
    assert bp_s.new_date == date(2026, 3, 9)
    assert bp_s.new_start is not None and bp_s.new_end is not None
    assert bp_s.new_start.astimezone(ny_tz).hour == 9
    assert bp_s.new_end.astimezone(ny_tz).hour == 10
    assert bp_s.new_start == datetime(2026, 3, 9, 13, 0, tzinfo=UTC)  # EDT = UTC-4

    # Fall-back check: pause 2026-10-31..2026-11-01 -> shifts to 2026-11-02 09:00-10:00 EST (14:00-15:00 UTC)
    t_fall = _make_task(
        title="Fall DST Task",
        scheduled_date=date(2026, 10, 31),
        estimated_minutes=60,
        scheduled_start=_local_utc(date(2026, 10, 31), 9, 0, "America/New_York"),
        scheduled_end=_local_utc(date(2026, 10, 31), 10, 0, "America/New_York"),
    )
    b_fall = _make_block(
        task_id=t_fall.task_id,
        block_date=date(2026, 10, 31),
        duration=60,
        start_time=t_fall.scheduled_start,
        end_time=t_fall.scheduled_end,
    )
    res_fall = engine.compute_shift(
        DominoShiftRequestDTO(
            mode="PAUSE",
            pause_start_date=date(2026, 10, 31),
            pause_end_date=date(2026, 11, 1),
            current_local_date=date(2026, 10, 31),
            target_date=date(2026, 11, 30),
            tasks=(t_fall,),
            blocks=(b_fall,),
            dependencies=(),
            availability=DominoAvailabilityInputDTO(
                mode="MODE_B",
                timezone="America/New_York",
                slots_by_weekday=slots,
            ),
        )
    )
    assert res_fall.status == "VALID"
    bp_f = res_fall.shifted_blocks[0]
    assert bp_f.new_date == date(2026, 11, 2)
    assert bp_f.new_start is not None and bp_f.new_end is not None
    assert bp_f.new_start.astimezone(ny_tz).hour == 9
    assert bp_f.new_end.astimezone(ny_tz).hour == 10
    assert bp_f.new_start == datetime(2026, 11, 2, 14, 0, tzinfo=UTC)  # EST = UTC-5


def test_resume_branches_early_on_time_clean_on_time_gcal_conflict_and_late() -> None:
    engine = create_domino_shift_engine()
    slots = {wd: (DominoSlotWindowDTO(start_minute=9 * 60, end_minute=11 * 60),) for wd in range(7)}
    avail = DominoAvailabilityInputDTO(mode="MODE_B", slots_by_weekday=slots)

    # 1. EARLY_RESUME: paused May 4..May 8 (tasks currently on May 11, May 12), resume early on May 6
    t1 = _make_task(
        title="T1",
        scheduled_date=date(2026, 5, 11),
        estimated_minutes=60,
        scheduled_start=_local_utc(date(2026, 5, 11), 9, 0),
        scheduled_end=_local_utc(date(2026, 5, 11), 10, 0),
    )
    t2 = _make_task(
        title="T2",
        scheduled_date=date(2026, 5, 12),
        estimated_minutes=60,
        scheduled_start=_local_utc(date(2026, 5, 12), 9, 0),
        scheduled_end=_local_utc(date(2026, 5, 12), 10, 0),
    )
    b1 = _make_block(
        task_id=t1.task_id,
        block_date=date(2026, 5, 11),
        duration=60,
        start_time=t1.scheduled_start,
        end_time=t1.scheduled_end,
    )
    b2 = _make_block(
        task_id=t2.task_id,
        block_date=date(2026, 5, 12),
        duration=60,
        start_time=t2.scheduled_start,
        end_time=t2.scheduled_end,
    )

    res_early = engine.compute_shift(
        DominoShiftRequestDTO(
            mode="EARLY_RESUME",
            pause_start_date=date(2026, 5, 4),
            pause_end_date=date(2026, 5, 8),
            current_local_date=date(2026, 5, 6),
            target_date=date(2026, 5, 20),
            tasks=(t1, t2),
            blocks=(b1, b2),
            dependencies=(
                DominoDependencyInputDTO(predecessor_id=t1.task_id, successor_id=t2.task_id),
            ),
            availability=avail,
        )
    )
    assert res_early.status == "VALID"
    early_blks = {bp.block_id: bp for bp in res_early.shifted_blocks}
    assert early_blks[b1.block_id].new_date == date(2026, 5, 6)
    assert early_blks[b1.block_id].new_start == _local_utc(date(2026, 5, 6), 9, 0)
    assert early_blks[b2.block_id].new_date == date(2026, 5, 6)
    assert early_blks[b2.block_id].new_start == _local_utc(date(2026, 5, 6), 10, 0)
    assert res_early.total_shifted_minutes == 120

    # 2. ON_TIME_RESUME (clean): paused May 4..May 10, resume on May 11 -> 0 changes
    res_on_time_clean = engine.compute_shift(
        DominoShiftRequestDTO(
            mode="ON_TIME_RESUME",
            pause_start_date=date(2026, 5, 4),
            pause_end_date=date(2026, 5, 10),
            current_local_date=date(2026, 5, 11),
            target_date=date(2026, 5, 20),
            tasks=(t1, t2),
            blocks=(b1, b2),
            dependencies=(),
            availability=avail,
        )
    )
    assert res_on_time_clean.status == "VALID"
    assert all(not bp.changed for bp in res_on_time_clean.shifted_blocks)
    assert all(not tp.changed for tp in res_on_time_clean.shifted_tasks)
    assert res_on_time_clean.total_shifted_minutes == 0
    assert res_on_time_clean.available_days_shifted == 0

    # 3. ON_TIME_RESUME (new GCal conflict on May 11 09:00-10:00): only T1 moves to 10:00-11:00, T2 untouched!
    res_on_time_conflict = engine.compute_shift(
        DominoShiftRequestDTO(
            mode="ON_TIME_RESUME",
            pause_start_date=date(2026, 5, 4),
            pause_end_date=date(2026, 5, 10),
            current_local_date=date(2026, 5, 11),
            target_date=date(2026, 5, 20),
            tasks=(t1, t2),
            blocks=(b1, b2),
            dependencies=(),
            availability=avail,
            occupied_intervals=(
                DominoOccupiedIntervalDTO(
                    block_date=date(2026, 5, 11),
                    start_minute=9 * 60,
                    end_minute=10 * 60,
                    duration_minutes=60,
                    source="GOOGLE_CALENDAR_BUSY",
                ),
            ),
        )
    )
    assert res_on_time_conflict.status == "VALID"
    conf_blks = {bp.block_id: bp for bp in res_on_time_conflict.shifted_blocks}
    assert conf_blks[b1.block_id].changed is True
    assert conf_blks[b1.block_id].new_date == date(2026, 5, 11)
    assert conf_blks[b1.block_id].new_start == _local_utc(date(2026, 5, 11), 10, 0)
    assert conf_blks[b2.block_id].changed is False
    assert conf_blks[b2.block_id].new_date == date(2026, 5, 12)
    assert res_on_time_conflict.total_shifted_minutes == 60

    # 4. LATE_RESUME: tasks on May 11 & May 12, learner resumes late on May 14 -> shifts from May 14
    res_late = engine.compute_shift(
        DominoShiftRequestDTO(
            mode="LATE_RESUME",
            pause_start_date=date(2026, 5, 4),
            pause_end_date=date(2026, 5, 10),
            current_local_date=date(2026, 5, 14),
            target_date=date(2026, 5, 13),
            tasks=(t1, t2),
            blocks=(b1, b2),
            dependencies=(),
            availability=DominoAvailabilityInputDTO(
                mode="MODE_B",
                slots_by_weekday={
                    wd: (DominoSlotWindowDTO(start_minute=9 * 60, end_minute=10 * 60),)
                    for wd in range(7)
                },
            ),
        )
    )
    assert res_late.status == "VALID"
    late_blks = {bp.block_id: bp for bp in res_late.shifted_blocks}
    assert late_blks[b1.block_id].new_date == date(2026, 5, 14)
    assert late_blks[b2.block_id].new_date == date(2026, 5, 15)
    assert res_late.projected_end_date == date(2026, 5, 15)
    assert res_late.deadline_exceeded is True


def test_on_time_resume_gcal_conflict_cascades_to_dag_dependent() -> None:
    engine = create_domino_shift_engine()
    slots = {wd: (DominoSlotWindowDTO(start_minute=9 * 60, end_minute=10 * 60),) for wd in range(7)}
    avail = DominoAvailabilityInputDTO(mode="MODE_B", slots_by_weekday=slots)

    t1 = _make_task(
        title="Step 1",
        scheduled_date=date(2026, 5, 11),
        estimated_minutes=60,
        scheduled_start=_local_utc(date(2026, 5, 11), 9, 0),
        scheduled_end=_local_utc(date(2026, 5, 11), 10, 0),
    )
    t2 = _make_task(
        title="Step 2",
        scheduled_date=date(2026, 5, 12),
        estimated_minutes=60,
        scheduled_start=_local_utc(date(2026, 5, 12), 9, 0),
        scheduled_end=_local_utc(date(2026, 5, 12), 10, 0),
    )
    b1 = _make_block(
        task_id=t1.task_id,
        block_date=date(2026, 5, 11),
        duration=60,
        start_time=t1.scheduled_start,
        end_time=t1.scheduled_end,
    )
    b2 = _make_block(
        task_id=t2.task_id,
        block_date=date(2026, 5, 12),
        duration=60,
        start_time=t2.scheduled_start,
        end_time=t2.scheduled_end,
    )

    res = engine.compute_shift(
        DominoShiftRequestDTO(
            mode="ON_TIME_RESUME",
            pause_start_date=date(2026, 5, 4),
            pause_end_date=date(2026, 5, 10),
            current_local_date=date(2026, 5, 11),
            target_date=date(2026, 5, 20),
            tasks=(t1, t2),
            blocks=(b1, b2),
            dependencies=(
                DominoDependencyInputDTO(predecessor_id=t1.task_id, successor_id=t2.task_id),
            ),
            availability=avail,
            occupied_intervals=(
                DominoOccupiedIntervalDTO(
                    block_date=date(2026, 5, 11),
                    start_minute=9 * 60,
                    end_minute=10 * 60,
                    duration_minutes=60,
                    source="GOOGLE_CALENDAR_BUSY",
                ),
            ),
        )
    )
    assert res.status == "VALID"
    by_blk = {bp.block_id: bp for bp in res.shifted_blocks}
    assert by_blk[b1.block_id].new_date == date(2026, 5, 12)
    assert by_blk[b2.block_id].new_date == date(2026, 5, 13)
    assert res.total_shifted_minutes == 120


def test_mode_b_soft_overflow_respects_workload_cap_and_self_cycle_and_invalid_tz_fallback() -> (
    None
):
    engine = create_domino_shift_engine()
    d_mon = date(2026, 5, 4)

    # 1. Soft overflow blocked by daily_workload_cap_minutes -> INVALID
    t_cap = _make_task(
        title="Cap Blocked",
        scheduled_date=d_mon,
        estimated_minutes=80,
        scheduled_start=_local_utc(d_mon, 20, 0, "UTC"),
        scheduled_end=_local_utc(d_mon, 21, 20, "UTC"),
    )
    b_cap = _make_block(
        task_id=t_cap.task_id,
        block_date=d_mon,
        duration=80,
        start_time=t_cap.scheduled_start,
        end_time=t_cap.scheduled_end,
    )
    slots = {
        wd: (DominoSlotWindowDTO(start_minute=20 * 60, end_minute=21 * 60),) for wd in range(7)
    }
    res_cap = engine.compute_shift(
        DominoShiftRequestDTO(
            mode="PAUSE",
            pause_start_date=d_mon,
            pause_end_date=d_mon,
            current_local_date=d_mon,
            target_date=date(2026, 5, 20),
            tasks=(t_cap,),
            blocks=(b_cap,),
            dependencies=(),
            availability=DominoAvailabilityInputDTO(
                mode="MODE_B",
                timezone="Invalid/Zone_Fallback_To_UTC",
                daily_workload_cap_minutes=70,
                slots_by_weekday=slots,
            ),
            horizon_days=7,
        )
    )
    assert res_cap.status == "INVALID"
    assert res_cap.violations[0].rule_code == "NO_AVAILABLE_SLOT_IN_HORIZON"

    # 2. Self-dependency cycle -> INVALID DAG_CYCLE_DETECTED
    res_self = engine.compute_shift(
        DominoShiftRequestDTO(
            mode="PAUSE",
            pause_start_date=d_mon,
            pause_end_date=d_mon,
            current_local_date=d_mon,
            target_date=date(2026, 5, 20),
            tasks=(t_cap,),
            blocks=(b_cap,),
            dependencies=(
                DominoDependencyInputDTO(predecessor_id=t_cap.task_id, successor_id=t_cap.task_id),
            ),
            availability=DominoAvailabilityInputDTO(mode="MODE_A"),
        )
    )
    assert res_self.status == "INVALID"
    assert res_self.violations[0].rule_code == "DAG_CYCLE_DETECTED"


async def test_schedule_change_log_adapter_persists_budget_flag_and_disruption_category() -> None:
    from src.evaluation.infrastructure.adapters.schedule_change_log_adapter import (
        ScheduleChangeLogAdapter,
    )
    from src.evaluation.infrastructure.orm.schedule_change_log_orm import ScheduleChangeLogORM

    added: list[object] = []

    class _FakeSession:
        def add(self, obj: object) -> None:
            added.append(obj)

        async def flush(self) -> None:
            return None

    adapter = ScheduleChangeLogAdapter(_FakeSession())  # type: ignore[arg-type]
    roadmap_id = uuid4()
    entry = await adapter.log_schedule_change(
        roadmap_id=roadmap_id,
        trigger_type="DOMINO_SHIFT",
        affected_tasks_count=3,
        total_shifted_minutes=180,
        counts_toward_budget=False,
        disruption_category="PLANNED_PAUSE",
        diff_payload={"available_days_shifted": 2},
        now=datetime(2026, 5, 4, 8, 0, tzinfo=UTC),
    )

    assert len(added) == 1
    orm_row = added[0]
    assert isinstance(orm_row, ScheduleChangeLogORM)
    assert orm_row.counts_toward_budget is False
    assert orm_row.disruption_category == "PLANNED_PAUSE"
    assert entry.counts_toward_budget is False
    assert entry.disruption_category == "PLANNED_PAUSE"


async def test_pause_record_adapter_list_active_pauses_and_complete_cancellation_rules() -> None:
    from src.evaluation.infrastructure.adapters.pause_record_adapter import PauseRecordAdapter
    from src.evaluation.infrastructure.orm.pause_record_orm import PauseRecordORM

    row_active = PauseRecordORM(
        id=uuid4(),
        roadmap_id=uuid4(),
        pause_start_date=date(2026, 5, 10),
        pause_end_date=date(2026, 5, 12),
        shifted_days=3,
        reason="Vacation",
        status="ACTIVE",
        created_at=datetime(2026, 5, 10, 1, 0, tzinfo=UTC),
        updated_at=datetime(2026, 5, 10, 1, 0, tzinfo=UTC),
    )

    class _FakeScalars:
        def __init__(self, rows: list[PauseRecordORM]) -> None:
            self._rows = rows

        def all(self) -> list[PauseRecordORM]:
            return list(self._rows)

    class _FakeResult:
        def __init__(self, rows: list[PauseRecordORM]) -> None:
            self._rows = rows

        def scalars(self) -> _FakeScalars:
            return _FakeScalars(self._rows)

    class _FakeSession:
        def __init__(self, rows: list[PauseRecordORM]) -> None:
            self._rows = rows

        async def execute(self, _stmt: object) -> _FakeResult:
            return _FakeResult(self._rows)

        async def flush(self) -> None:
            return None

    adapter = PauseRecordAdapter(_FakeSession([row_active]))  # type: ignore[arg-type]
    listed = await adapter.list_active_pauses()
    assert len(listed) == 1
    assert listed[0].id == row_active.id
    assert listed[0].status == "ACTIVE"

    # actual_end_date < pause_start_date -> CANCELLED, preserving valid CHECK constraint values
    cancelled = await adapter.complete_active_pause(
        roadmap_id=row_active.roadmap_id,
        actual_end_date=date(2026, 5, 9),
        now=datetime(2026, 5, 10, 2, 0, tzinfo=UTC),
    )
    assert cancelled is not None
    assert cancelled.status == "CANCELLED"
    assert cancelled.pause_end_date == date(2026, 5, 12)
    assert cancelled.shifted_days == 3

    # Reset to ACTIVE and complete with actual_end_date >= pause_start_date -> COMPLETED
    row_active.status = "ACTIVE"
    completed = await adapter.complete_active_pause(
        roadmap_id=row_active.roadmap_id,
        actual_end_date=date(2026, 5, 11),
        now=datetime(2026, 5, 12, 2, 0, tzinfo=UTC),
    )
    assert completed is not None
    assert completed.status == "COMPLETED"
    assert completed.pause_end_date == date(2026, 5, 11)
    assert completed.shifted_days == 2


def test_non_planned_active_blocks_not_double_counted_as_blockless_units() -> None:
    # Pause May 4..May 5 (anchor May 6); Mode A daily quota = 120m.
    # t_in_progress has an IN_PROGRESS block on May 6 (60m, fixed occupancy).
    # t_missed has a MISSED block on May 4 (60m, fixed occupancy).
    # t_rescheduled has a RESCHEDULED block on May 5 (60m, fixed occupancy).
    # t_planned has a PLANNED block on May 4 (60m, eligible to shift -> May 6 alongside t_in_progress).
    engine = create_domino_shift_engine()
    d_mon = date(2026, 5, 4)
    d_tue = date(2026, 5, 5)
    d_wed = date(2026, 5, 6)

    t_in_progress = _make_task(
        title="In Progress Task",
        scheduled_date=d_wed,
        estimated_minutes=60,
        status="IN_PROGRESS",
    )
    t_missed = _make_task(
        title="Missed Task",
        scheduled_date=d_mon,
        estimated_minutes=60,
        status="TODO",
    )
    t_rescheduled = _make_task(
        title="Rescheduled Task",
        scheduled_date=d_tue,
        estimated_minutes=60,
        status="TODO",
    )
    t_planned = _make_task(
        title="Planned Task",
        scheduled_date=d_mon,
        estimated_minutes=60,
        status="TODO",
    )

    b_in_progress = _make_block(
        task_id=t_in_progress.task_id,
        block_date=d_wed,
        duration=60,
        status="IN_PROGRESS",
    )
    b_missed = _make_block(
        task_id=t_missed.task_id,
        block_date=d_mon,
        duration=60,
        status="MISSED",
    )
    b_rescheduled = _make_block(
        task_id=t_rescheduled.task_id,
        block_date=d_tue,
        duration=60,
        status="RESCHEDULED",
    )
    b_planned = _make_block(
        task_id=t_planned.task_id,
        block_date=d_mon,
        duration=60,
        status="PLANNED",
    )

    res = engine.compute_shift(
        DominoShiftRequestDTO(
            mode="PAUSE",
            pause_start_date=d_mon,
            pause_end_date=d_tue,
            current_local_date=d_mon,
            target_date=date(2026, 5, 20),
            tasks=(t_in_progress, t_missed, t_rescheduled, t_planned),
            blocks=(b_in_progress, b_missed, b_rescheduled, b_planned),
            dependencies=(),
            availability=DominoAvailabilityInputDTO(mode="MODE_A", default_daily_quota_minutes=120),
        )
    )

    assert res.status == "VALID"
    assert [bp.block_id for bp in res.shifted_blocks] == [b_planned.block_id]
    assert [tp.task_id for tp in res.shifted_tasks] == [t_planned.task_id]
    # Because b_in_progress occupies 60m on May 6 (not 120m double-counted), b_planned fits on May 6!
    assert res.shifted_blocks[0].new_date == d_wed
    assert res.total_shifted_minutes == 60
    assert res.projected_end_date == d_wed


def test_tight_horizon_mode_b_unpins_dag_blocking_protected_successor() -> None:
    # Pause Mon May 4 (anchor Tue May 5), tight horizon_days=1 -> horizon_end = Wed May 6.
    # Tue May 5 (weekday=1) has the ONLY 120m slot (09:00-11:00).
    # Wed May 6 (weekday=2) only has a 60m slot (09:00-10:00) — too small for T1 (120m) even with 30m soft overflow.
    # T1 (120m, unprotected, Mon May 4) -> T2 (60m, protected, Tue May 5 09:00-10:00).
    # Initially T2 is pinned on Tue 09:00-10:00, leaving only 60m on Tue and 60m on Wed so T1 cannot allocate.
    # Engine must detect T2 is a pinned DAG successor of T1, unpin T2, and converge to VALID!
    engine = create_domino_shift_engine()
    d_mon = date(2026, 5, 4)
    d_tue = date(2026, 5, 5)
    d_wed = date(2026, 5, 6)

    t1 = _make_task(
        title="Predecessor Heavy",
        scheduled_date=d_mon,
        estimated_minutes=120,
        scheduled_start=_local_utc(d_mon, 9, 0),
        scheduled_end=_local_utc(d_mon, 11, 0),
    )
    t2 = _make_task(
        title="Protected Successor",
        scheduled_date=d_tue,
        estimated_minutes=60,
        scheduled_start=_local_utc(d_tue, 9, 0),
        scheduled_end=_local_utc(d_tue, 10, 0),
    )
    b1 = _make_block(
        task_id=t1.task_id,
        block_date=d_mon,
        duration=120,
        start_time=t1.scheduled_start,
        end_time=t1.scheduled_end,
        is_protected=False,
    )
    b2 = _make_block(
        task_id=t2.task_id,
        block_date=d_tue,
        duration=60,
        start_time=t2.scheduled_start,
        end_time=t2.scheduled_end,
        is_protected=True,
    )

    avail = DominoAvailabilityInputDTO(
        mode="MODE_B",
        slots_by_weekday={
            1: (DominoSlotWindowDTO(start_minute=9 * 60, end_minute=11 * 60),),
            2: (DominoSlotWindowDTO(start_minute=9 * 60, end_minute=10 * 60),),
        },
    )

    res = engine.compute_shift(
        DominoShiftRequestDTO(
            mode="PAUSE",
            pause_start_date=d_mon,
            pause_end_date=d_mon,
            current_local_date=d_mon,
            target_date=date(2026, 5, 20),
            tasks=(t1, t2),
            blocks=(b1, b2),
            dependencies=(
                DominoDependencyInputDTO(predecessor_id=t1.task_id, successor_id=t2.task_id),
            ),
            availability=avail,
            horizon_days=1,
        )
    )

    assert res.status == "VALID"
    assert res.violations == ()
    by_blk = {bp.block_id: bp for bp in res.shifted_blocks}
    assert by_blk[b1.block_id].new_date == d_tue
    assert by_blk[b1.block_id].new_start == _local_utc(d_tue, 9, 0)
    assert by_blk[b1.block_id].new_end == _local_utc(d_tue, 11, 0)
    assert by_blk[b2.block_id].new_date == d_wed
    assert by_blk[b2.block_id].new_start == _local_utc(d_wed, 9, 0)
    assert by_blk[b2.block_id].new_end == _local_utc(d_wed, 10, 0)
    assert res.protected_blocks_shifted == (b2.block_id,)

    # Also verify transitive chain (T1 -> T_mid -> T2) unpins pinned protected T2
    d_thu = date(2026, 5, 7)
    t_mid = _make_task(
        title="Middle Unprotected",
        scheduled_date=d_mon,
        estimated_minutes=60,
        scheduled_start=_local_utc(d_mon, 11, 0),
        scheduled_end=_local_utc(d_mon, 12, 0),
    )
    b_mid = _make_block(
        task_id=t_mid.task_id,
        block_date=d_mon,
        duration=60,
        start_time=t_mid.scheduled_start,
        end_time=t_mid.scheduled_end,
        is_protected=False,
    )
    avail_chain = DominoAvailabilityInputDTO(
        mode="MODE_B",
        slots_by_weekday={
            1: (DominoSlotWindowDTO(start_minute=9 * 60, end_minute=11 * 60),),
            2: (DominoSlotWindowDTO(start_minute=9 * 60, end_minute=10 * 60),),
            3: (DominoSlotWindowDTO(start_minute=9 * 60, end_minute=10 * 60),),
        },
    )
    res_chain = engine.compute_shift(
        DominoShiftRequestDTO(
            mode="PAUSE",
            pause_start_date=d_mon,
            pause_end_date=d_mon,
            current_local_date=d_mon,
            target_date=date(2026, 5, 20),
            tasks=(t1, t_mid, t2),
            blocks=(b1, b_mid, b2),
            dependencies=(
                DominoDependencyInputDTO(predecessor_id=t1.task_id, successor_id=t_mid.task_id),
                DominoDependencyInputDTO(predecessor_id=t_mid.task_id, successor_id=t2.task_id),
            ),
            availability=avail_chain,
            horizon_days=2,
        )
    )
    assert res_chain.status == "VALID"
    chain_by_blk = {bp.block_id: bp for bp in res_chain.shifted_blocks}
    assert chain_by_blk[b1.block_id].new_date == d_tue
    assert chain_by_blk[b_mid.block_id].new_date == d_wed
    assert chain_by_blk[b2.block_id].new_date == d_thu
    assert res_chain.protected_blocks_shifted == (b2.block_id,)


# ---------------------------------------------------------------------------
# FR-PAUSE-002: resume/shift must never invert the original task order.
# ---------------------------------------------------------------------------


def _five_daily_lessons(start: date) -> tuple[DominoTaskInputDTO, ...]:
    return tuple(
        _make_task(title=f"Bai {i + 1}", scheduled_date=date.fromordinal(start.toordinal() + i))
        for i in range(5)
    )


def test_on_time_resume_conflict_never_pulls_future_lesson_before_earlier_ones() -> None:
    engine = create_domino_shift_engine()
    lessons = _five_daily_lessons(date(2026, 12, 7))  # Mon..Fri
    res = engine.compute_shift(
        DominoShiftRequestDTO(
            mode="ON_TIME_RESUME",
            pause_start_date=date(2026, 12, 1),
            pause_end_date=date(2026, 12, 6),
            current_local_date=date(2026, 12, 7),
            target_date=None,
            tasks=lessons,
            blocks=(),
            dependencies=(),
            availability=DominoAvailabilityInputDTO(mode="MODE_A", default_daily_quota_minutes=120),
            occupied_intervals=(
                DominoOccupiedIntervalDTO(
                    block_date=date(2026, 12, 11),
                    start_minute=None,
                    end_minute=None,
                    duration_minutes=120,
                ),
            ),
        )
    )
    assert res.status == "VALID"
    by_id = {tp.task_id: tp for tp in res.shifted_tasks}
    new_dates = [by_id[t.task_id].new_date for t in lessons]
    assert new_dates == sorted(new_dates)
    assert all(by_id[t.task_id].new_date >= t.scheduled_date for t in lessons)
    assert by_id[lessons[4].task_id].new_date == date(2026, 12, 12)
    assert [by_id[t.task_id].changed for t in lessons] == [False, False, False, False, True]


def test_early_resume_may_pull_lessons_earlier_but_preserves_order() -> None:
    engine = create_domino_shift_engine()
    long_first = _make_task(title="Bai 1", scheduled_date=date(2026, 5, 11), estimated_minutes=60)
    short_second = _make_task(title="Bai 2", scheduled_date=date(2026, 5, 12), estimated_minutes=30)
    res = engine.compute_shift(
        DominoShiftRequestDTO(
            mode="EARLY_RESUME",
            pause_start_date=date(2026, 5, 4),
            pause_end_date=date(2026, 5, 10),
            current_local_date=date(2026, 5, 6),
            target_date=None,
            tasks=(long_first, short_second),
            blocks=(),
            dependencies=(),
            availability=DominoAvailabilityInputDTO(mode="MODE_A", default_daily_quota_minutes=60),
            occupied_intervals=(
                DominoOccupiedIntervalDTO(
                    block_date=date(2026, 5, 6),
                    start_minute=None,
                    end_minute=None,
                    duration_minutes=30,
                ),
            ),
        )
    )
    assert res.status == "VALID"
    by_id = {tp.task_id: tp for tp in res.shifted_tasks}
    assert by_id[long_first.task_id].new_date == date(2026, 5, 7)
    assert by_id[short_second.task_id].new_date >= by_id[long_first.task_id].new_date


def test_pause_deadline_overrun_reports_actionable_overrun_metrics() -> None:
    engine = create_domino_shift_engine()
    lessons = _five_daily_lessons(date(2026, 12, 7))
    res = engine.compute_shift(
        DominoShiftRequestDTO(
            mode="PAUSE",
            pause_start_date=date(2026, 12, 7),
            pause_end_date=date(2026, 12, 13),
            current_local_date=date(2026, 12, 7),
            target_date=date(2026, 12, 14),
            tasks=lessons,
            blocks=(),
            dependencies=(),
            availability=DominoAvailabilityInputDTO(mode="MODE_A", default_daily_quota_minutes=60),
        )
    )
    assert res.status == "VALID"
    assert res.deadline_exceeded is True
    assert res.projected_end_date == date(2026, 12, 18)
    assert res.deadline_overrun_days == 4
    assert res.remaining_minutes_after_target == 240


# ---------------------------------------------------------------------------
# find_earliest_slot: placement of one new remedial block (Prove Mode v2 revision).
# ---------------------------------------------------------------------------


def test_find_earliest_slot_mode_b_skips_busy_time_and_returns_local_wall_clock() -> None:
    engine = create_domino_shift_engine()
    slots = {
        wd: (DominoSlotWindowDTO(start_minute=19 * 60, end_minute=21 * 60),) for wd in range(7)
    }
    placement = engine.find_earliest_slot(
        DominoSlotSearchRequestDTO(
            earliest_date=date(2026, 12, 7),
            duration_minutes=20,
            availability=DominoAvailabilityInputDTO(mode="MODE_B", slots_by_weekday=slots),
            occupied_intervals=(
                DominoOccupiedIntervalDTO(
                    block_date=date(2026, 12, 7),
                    start_minute=19 * 60,
                    end_minute=20 * 60 + 50,
                    duration_minutes=110,
                    source="GOOGLE_CALENDAR_BUSY",
                ),
            ),
        )
    )
    assert placement is not None
    assert placement.block_date == date(2026, 12, 8)  # only 10 free minutes left on Dec 7
    assert placement.start_time == _local_utc(date(2026, 12, 8), 19, 0)
    assert placement.end_time == _local_utc(date(2026, 12, 8), 19, 20)


def test_find_earliest_slot_returns_none_when_horizon_has_no_capacity() -> None:
    engine = create_domino_shift_engine()
    placement = engine.find_earliest_slot(
        DominoSlotSearchRequestDTO(
            earliest_date=date(2026, 12, 7),
            duration_minutes=20,
            availability=DominoAvailabilityInputDTO(
                mode="MODE_A", default_daily_quota_minutes=60, disabled_weekdays=frozenset(range(7))
            ),
            horizon_days=7,
        )
    )
    assert placement is None
