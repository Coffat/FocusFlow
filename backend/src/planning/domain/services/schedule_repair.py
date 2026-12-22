"""Minimal-perturbation rescheduling (FR-PLAN-002 rule 5, FR-ADAPT-002).

Keep every session that is still valid and move only what has to move.
"""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from typing import Any, Literal

from src.planning.domain.services.spatio_temporal_engine import (
    SpatioTemporalRuleEngine,
    weekly_cap_ladder,
)
from src.planning.domain.services.validation_types import (
    AvailabilityConfigurationDTO,
    ScheduleAllocationResult,
    parse_iso_date,
    parse_iso_datetime,
)

type MoveReason = Literal[
    "OVERDUE_OR_UNSCHEDULED",
    "OUTSIDE_AVAILABILITY",
    "WEEKLY_COMMITMENT_EXCEEDED",
    "PREREQUISITE_MOVED",
]


@dataclass(frozen=True, slots=True)
class ScheduleRepairResult:
    allocation: ScheduleAllocationResult
    # task_id -> why it could not stay where it was
    move_reasons: Mapping[str, MoveReason]
    # The requested lighter days did not leave enough room, so the normal daily cap was used.
    light_load_relaxed: bool = False


def _tid(task: Mapping[str, Any]) -> str:
    return str(task.get("task_id") or task.get("id"))


def _start_key(task: Mapping[str, Any]) -> str:
    start = parse_iso_datetime(task.get("scheduled_start"))
    return start.isoformat() if start is not None else str(task.get("scheduled_date") or "~")


def _unpin(task: Mapping[str, Any]) -> dict[str, Any]:
    cleared = {**task, "scheduled_date": None, "scheduled_start": None, "scheduled_end": None}
    cleared.pop("pinned_schedule_blocks", None)
    return cleared


def _still_valid(
    tasks: Sequence[Mapping[str, Any]],
    availability: AvailabilityConfigurationDTO,
    *,
    start_date: date,
    target_date: date | None,
    existing_tasks: Sequence[Any] | None,
    protected_ids: set[str],
) -> dict[str, MoveReason]:
    """Return the scheduled tasks that can no longer stay, with the reason."""
    engine = SpatioTemporalRuleEngine
    # A lighter recovery load limits what gets added; it never evicts a session that already fits.
    ctx = engine._build_calendar_context(
        replace(availability, daily_load_percent=100), existing_tasks=existing_tasks
    )
    used: dict[date, int] = dict(ctx["existing_used"])
    busy: dict[date, list[tuple[int, int]]] = {
        d: list(ivs) for d, ivs in ctx["existing_intervals"].items()
    }
    reasons: dict[str, MoveReason] = {}

    scheduled = [t for t in tasks if parse_iso_date(t.get("scheduled_date")) is not None]
    # Protected sessions claim their room first; the rest follow in calendar order.
    scheduled.sort(key=lambda t: (_tid(t) not in protected_ids, _start_key(t)))
    for task in scheduled:
        tid = _tid(task)
        entries, _, _ = engine._extract_pinned_blocks_and_anchor(
            task, tid=tid, effort=int(task.get("estimated_minutes") or 0), tz_name=ctx["timezone"]
        )
        trial_used: Counter[date] = Counter()
        reason: MoveReason | None = None
        if tid not in protected_ids:
            for day, start, end, minutes in entries:
                free, room, _ = engine._day_free_windows(
                    ctx,
                    day,
                    earliest_min=0,
                    used_today=used.get(day, 0) + trial_used[day],
                    occupied=busy.get(day, ()),
                    next_day_occupied=busy.get(day + timedelta(days=1), ()),
                )
                merged: list[tuple[int, int]] = []
                for s, e in sorted(free):
                    if merged and s <= merged[-1][1]:
                        merged[-1] = (merged[-1][0], max(merged[-1][1], e))
                    else:
                        merged.append((s, e))
                out_of_range = day < start_date or (target_date is not None and day > target_date)
                fits = any(s <= start and end <= e for s, e in merged)
                if out_of_range or not fits or minutes > room:
                    reason = "OUTSIDE_AVAILABILITY"
                    break
                if minutes > engine._week_room(ctx, day, used, trial_used):
                    reason = "WEEKLY_COMMITMENT_EXCEEDED"
                    break
                trial_used[day] += minutes
        if reason is not None:
            reasons[tid] = reason
            continue
        for day, start, end, minutes in entries:
            busy.setdefault(day, []).append((start, end))
            used[day] = used.get(day, 0) + minutes
    return reasons


def _successors_out_of_order(
    tasks: Sequence[Mapping[str, Any]],
    dependencies: Sequence[Mapping[str, Any]],
    movable_pins: set[str],
) -> set[str]:
    """Kept sessions that would now start before a prerequisite ends (or has no slot)."""
    by_id = {_tid(t): t for t in tasks}
    late: set[str] = set()
    for dep in dependencies:
        if dep.get("is_mandatory", True) is False:
            continue
        succ_id = str(dep.get("successor_id") or "")
        pred = by_id.get(str(dep.get("predecessor_id") or ""))
        succ = by_id.get(succ_id)
        if pred is None or succ is None or succ_id not in movable_pins:
            continue
        pred_end = parse_iso_datetime(pred.get("scheduled_end"))
        succ_start = parse_iso_datetime(succ.get("scheduled_start"))
        if pred_end is None or succ_start is None or pred_end > succ_start:
            late.add(succ_id)
    return late


def repair_schedule(
    tasks: Sequence[dict[str, Any]],
    availability: AvailabilityConfigurationDTO,
    *,
    start_date: date,
    target_date: date | None,
    dependencies: Sequence[dict[str, Any]],
    existing_tasks: Sequence[Any] | None,
    milestone_order_map: dict[str, int] | None,
    preferred_session_minutes: int,
    protected_ids: set[str],
) -> ScheduleRepairResult | None:
    """Move as few sessions as possible; `None` when only a full re-plan can place everything.

    `tasks` carry their current slot. Tasks without one (overdue, backlog) are placed as early as
    possible. A kept session is released only when it breaks a hard rule, the weekly commitment,
    or would start before a prerequisite that had to move.
    """
    for cap in weekly_cap_ladder(availability.weekly_commitment_minutes):
        capped = replace(availability, weekly_commitment_minutes=cap)
        reasons: dict[str, MoveReason] = {
            _tid(t): "OVERDUE_OR_UNSCHEDULED"
            for t in tasks
            if parse_iso_date(t.get("scheduled_date")) is None
        }
        reasons |= _still_valid(
            tasks,
            capped,
            start_date=start_date,
            target_date=target_date,
            existing_tasks=existing_tasks,
            protected_ids=protected_ids,
        )
        while True:
            items = [_unpin(t) if _tid(t) in reasons else dict(t) for t in tasks]
            result = SpatioTemporalRuleEngine._allocate_task_sessions_once(
                items,
                capped,
                start_date=start_date,
                target_date=target_date,
                dependencies=dependencies,
                existing_tasks=existing_tasks,
                milestone_order_map=milestone_order_map,
                preferred_session_minutes=preferred_session_minutes,
                estimation_bias_beta=1.0,
                soft_pacing_v2_enabled=False,
            )
            movable_pins = {_tid(t) for t in tasks} - set(reasons) - protected_ids
            late = _successors_out_of_order(result.tasks, dependencies, movable_pins)
            if not late:
                break
            reasons |= dict.fromkeys(late, "PREREQUISITE_MOVED")
        order_broken = _successors_out_of_order(
            result.tasks, dependencies, {_tid(t) for t in tasks}
        )
        if result.unscheduled_diagnostics or order_broken:
            continue
        moved = _moved_ids(tasks, result.tasks)
        if moved:
            # A tight chain can cascade further than a fresh plan would; keep whichever moves less.
            fresh = SpatioTemporalRuleEngine._allocate_task_sessions_once(
                [dict(t) if _tid(t) in protected_ids else _unpin(t) for t in tasks],
                capped,
                start_date=start_date,
                target_date=target_date,
                dependencies=dependencies,
                existing_tasks=existing_tasks,
                milestone_order_map=milestone_order_map,
                preferred_session_minutes=preferred_session_minutes,
                estimation_bias_beta=1.0,
            )
            fresh_moved = _moved_ids(tasks, fresh.tasks)
            if not fresh.unscheduled_diagnostics and len(fresh_moved) < len(moved):
                result, moved = fresh, fresh_moved
        return ScheduleRepairResult(
            allocation=result,
            move_reasons={tid: reasons.get(tid, "PREREQUISITE_MOVED") for tid in sorted(moved)},
        )
    if availability.daily_load_percent < 100:
        relaxed = repair_schedule(
            tasks,
            replace(availability, daily_load_percent=100),
            start_date=start_date,
            target_date=target_date,
            dependencies=dependencies,
            existing_tasks=existing_tasks,
            milestone_order_map=milestone_order_map,
            preferred_session_minutes=preferred_session_minutes,
            protected_ids=protected_ids,
        )
        return replace(relaxed, light_load_relaxed=True) if relaxed is not None else None
    return None


def _moved_ids(before: Sequence[Mapping[str, Any]], after: Sequence[Mapping[str, Any]]) -> set[str]:
    old = {_tid(t): (_moment(t, "scheduled_start"), _moment(t, "scheduled_end")) for t in before}
    return {
        _tid(t)
        for t in after
        if (_moment(t, "scheduled_start"), _moment(t, "scheduled_end")) != old.get(_tid(t))
    }


def _moment(task: Mapping[str, Any], key: str) -> datetime | None:
    return parse_iso_datetime(task.get(key))


def weekly_commitment_warnings(
    blocks: Sequence[Mapping[str, Any]], commitment_minutes: int | None
) -> list[str]:
    """Tell the learner which weeks go over the hours they committed to."""
    if not commitment_minutes:
        return []
    per_week: Counter[date] = Counter()
    for block in blocks:
        day = parse_iso_date(block.get("block_date"))
        if day is not None:
            per_week[day - timedelta(days=day.weekday())] += int(
                block.get("scheduled_duration_minutes") or 0
            )
    over = {week: mins for week, mins in per_week.items() if mins > commitment_minutes}
    if not over:
        return []
    week, peak = max(over.items(), key=lambda kv: kv[1])
    return [
        f"{len(over)} tuần cần học nhiều hơn mức {_hours(commitment_minutes)} giờ/tuần bạn cam kết "
        f"để kịp ngày mục tiêu (cao nhất {_hours(peak)} giờ, tuần từ {week:%d/%m}). "
        "Bạn có thể lùi ngày mục tiêu hoặc giảm bớt nội dung."
    ]


def _hours(minutes: int) -> str:
    return f"{minutes / 60:.1f}".rstrip("0").rstrip(".").replace(".", ",")


def next_quarter_hour(now_local: datetime) -> datetime:
    """Round up to the next quarter hour so nothing is placed in time already gone."""
    base = now_local.replace(second=0, microsecond=0)
    return base + timedelta(minutes=(-base.minute) % 15 or (15 if now_local > base else 0))
