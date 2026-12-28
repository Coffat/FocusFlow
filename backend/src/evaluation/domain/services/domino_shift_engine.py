"""Pure deterministic Domino Shift Engine for Pause / Resume schedule adaptation (UC-22, BUSR-07).

Zero I/O, zero SQLAlchemy, zero `datetime.now()` / `date.today()`, zero cross-context imports
outside `src.evaluation.public_api`.
"""

from __future__ import annotations

import heapq
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from src.evaluation.public_api import (
    DominoAvailabilityInputDTO,
    DominoBlockInputDTO,
    DominoDependencyInputDTO,
    DominoOccupiedIntervalDTO,
    DominoShiftEnginePort,
    DominoShiftRequestDTO,
    DominoShiftResultDTO,
    DominoSlotPlacementDTO,
    DominoSlotSearchRequestDTO,
    DominoSlotWindowDTO,
    DominoSoftOverflowWarningDTO,
    DominoTaskInputDTO,
    DominoViolationDTO,
    ShiftedBlockPlanDTO,
    ShiftedTaskPlanDTO,
)
from src.shared_kernel.domain.schedule_limits import SOFT_OVERFLOW_MAX_MINUTES

# Same lead time as remedial revision slots, so a re-allocated session never starts this instant.
RESUME_LEAD_MINUTES: int = 15
DEFAULT_ALLOWED_WINDOW_START_MINUTE: int = 8 * 60
DEFAULT_ALLOWED_WINDOW_END_MINUTE: int = 22 * 60
_INACTIVE_TASK_STATUSES: frozenset[str] = frozenset({"COMPLETED", "CANCELLED"})
_INACTIVE_BLOCK_STATUSES: frozenset[str] = frozenset({"COMPLETED", "CANCELLED", "SKIPPED"})
_EXTERNAL_BUSY_SOURCES: frozenset[str] = frozenset(
    {
        "GOOGLE_CALENDAR",
        "GOOGLE_CALENDAR_BUSY",
        "GCAL",
        "GCAL_BUSY",
        "CALENDAR_BUSY",
        "EXTERNAL_CALENDAR",
    }
)


@dataclass(frozen=True, slots=True)
class _ShiftUnit:
    unit_id: str
    is_block: bool
    block: DominoBlockInputDTO | None
    task: DominoTaskInputDTO | None
    task_id: UUID
    task_index: int
    title: str
    sequence_in_task: int
    orig_date: date
    orig_start_min: int | None
    orig_end_min: int | None
    has_time_bounds: bool
    duration_minutes: int
    is_protected: bool
    priority: bool = False


@dataclass(frozen=True, slots=True)
class _UnitPlacement:
    new_date: date
    new_start_min: int | None
    new_end_min: int | None
    overflow_minutes: int = 0


@dataclass(slots=True)
class _OccupancyState:
    study_minutes_by_date: dict[date, int] = field(default_factory=lambda: defaultdict(int))
    timed_intervals: dict[date, list[tuple[int, int]]] = field(
        default_factory=lambda: defaultdict(list)
    )
    allocated_intervals: dict[date, list[tuple[int, int]]] = field(
        default_factory=lambda: defaultdict(list)
    )

    def clone(self) -> _OccupancyState:
        return _OccupancyState(
            study_minutes_by_date=defaultdict(int, self.study_minutes_by_date),
            timed_intervals=defaultdict(
                list, {d: list(ivs) for d, ivs in self.timed_intervals.items()}
            ),
            allocated_intervals=defaultdict(
                list, {d: list(ivs) for d, ivs in self.allocated_intervals.items()}
            ),
        )

    def add_interval(
        self,
        *,
        base_date: date,
        start_min: int | None,
        end_min: int | None,
        duration_minutes: int,
        counts_as_study: bool,
        is_roadmap_unit: bool,
    ) -> None:
        if counts_as_study and duration_minutes > 0:
            self.study_minutes_by_date[base_date] += duration_minutes
        if start_min is None or end_min is None or end_min <= start_min:
            return
        if is_roadmap_unit:
            self.allocated_intervals[base_date].append((start_min, end_min))
        cur_s = start_min
        while cur_s < end_min:
            day_offset = cur_s // 1440
            day_date = base_date + timedelta(days=day_offset)
            local_s = cur_s - day_offset * 1440
            local_e = min(1440, end_min - day_offset * 1440)
            if local_e > local_s:
                self.timed_intervals[day_date].append((local_s, local_e))
            cur_s = (day_offset + 1) * 1440

    def combined_timed_for_day(self, day_date: date) -> list[tuple[int, int]]:
        combined = list(self.timed_intervals.get(day_date, ()))
        next_day_ivs = self.timed_intervals.get(day_date + timedelta(days=1))
        if next_day_ivs:
            combined.extend((s + 1440, e + 1440) for s, e in next_day_ivs)
        return combined


def _occupancy_from_intervals(
    occupied_intervals: tuple[DominoOccupiedIntervalDTO, ...],
) -> _OccupancyState:
    state = _OccupancyState()
    for occ in occupied_intervals:
        is_external = occ.source.strip().upper() in _EXTERNAL_BUSY_SOURCES
        occ_s = occ.start_minute
        occ_e = occ.end_minute
        if occ_s is not None and occ_e is not None and occ_e <= occ_s:
            occ_e = occ_e + 1440
        counts_as_study = (not is_external) or (occ_s is None and occ_e is None)
        state.add_interval(
            base_date=occ.block_date,
            start_min=occ_s,
            end_min=occ_e,
            duration_minutes=max(0, int(occ.duration_minutes)),
            counts_as_study=counts_as_study,
            is_roadmap_unit=False,
        )
    return state


def _resolve_zone(tz_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        return ZoneInfo("UTC")


def _utc_to_local_minute(dt: datetime | None, base_date: date, tz: ZoneInfo) -> int | None:
    if dt is None:
        return None
    aware = dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt
    local_dt = aware.astimezone(tz)
    day_diff = (local_dt.date() - base_date).days
    return day_diff * 1440 + local_dt.hour * 60 + local_dt.minute


def _local_date_minute_to_utc(local_date: date, minute_of_day: int, tz: ZoneInfo) -> datetime:
    day_offset, rem_min = divmod(minute_of_day, 1440)
    target_date = local_date + timedelta(days=day_offset)
    hour, minute = divmod(rem_min, 60)
    local_dt = datetime(
        target_date.year,
        target_date.month,
        target_date.day,
        hour,
        minute,
        tzinfo=tz,
    )
    return local_dt.astimezone(UTC)


def _normalize_slots_by_weekday(
    slots_by_weekday: dict[int, tuple[DominoSlotWindowDTO, ...]],
) -> dict[int, tuple[tuple[int, int], ...]]:
    normalized: dict[int, tuple[tuple[int, int], ...]] = {}
    for weekday, raw_slots in slots_by_weekday.items():
        day_key = weekday % 7
        ranges: list[tuple[int, int]] = []
        for slot in raw_slots:
            s_m = int(slot.start_minute)
            e_m = int(slot.end_minute)
            if slot.end_day_offset > 0:
                e_m += 1440 * int(slot.end_day_offset)
            elif e_m <= s_m:
                e_m += 1440
            if e_m > s_m:
                ranges.append((s_m, e_m))
        if not ranges:
            continue
        ranges.sort(key=lambda iv: (iv[0], iv[1]))
        merged: list[tuple[int, int]] = [ranges[0]]
        for cur_s, cur_e in ranges[1:]:
            prev_s, prev_e = merged[-1]
            if cur_s <= prev_e:
                merged[-1] = (prev_s, max(prev_e, cur_e))
            else:
                merged.append((cur_s, cur_e))
        normalized[day_key] = tuple(merged)
    return normalized


def _subtract_intervals(
    base_intervals: tuple[tuple[int, int], ...] | list[tuple[int, int]],
    occupied: list[tuple[int, int]],
    *,
    earliest_min: int = 0,
) -> list[tuple[int, int]]:
    if not base_intervals:
        return []
    sorted_occ = sorted(((s, e) for s, e in occupied if e > s), key=lambda iv: (iv[0], iv[1]))
    free: list[tuple[int, int]] = []
    for base_s, base_e in base_intervals:
        cur_s = max(base_s, earliest_min)
        if cur_s >= base_e:
            continue
        for occ_s, occ_e in sorted_occ:
            if occ_e <= cur_s:
                continue
            if occ_s >= base_e:
                break
            if occ_s > cur_s:
                free.append((cur_s, occ_s))
            cur_s = max(cur_s, occ_e)
            if cur_s >= base_e:
                break
        if cur_s < base_e:
            free.append((cur_s, base_e))
    return free


def _has_overlap(start_min: int, end_min: int, occupied: list[tuple[int, int]]) -> bool:
    return any(occ_s < end_min and occ_e > start_min for occ_s, occ_e in occupied)


def _advance_bound(
    cur: tuple[date, int | None] | None,
    cand_date: date,
    cand_min: int | None,
) -> tuple[date, int | None]:
    if cand_min is not None and cand_min >= 1440:
        day_shift, rem_min = divmod(cand_min, 1440)
        cand_date = cand_date + timedelta(days=day_shift)
        cand_min = rem_min
    if cur is None:
        return (cand_date, cand_min)
    cur_date, cur_min = cur
    if cand_date > cur_date:
        return (cand_date, cand_min)
    if cand_date < cur_date:
        return cur
    if cand_min is None:
        return cur
    if cur_min is None:
        return (cand_date, cand_min)
    return (cand_date, max(cur_min, cand_min))


def _max_date(cur: date | None, cand: date) -> date:
    return cand if cur is None or cand > cur else cur


def _overrun_metrics(
    *,
    target_date: date | None,
    projected_end_date: date | None,
    placements: list[tuple[date, int]],
) -> tuple[int, int]:
    """Return (calendar days past target, minutes of re-allocated work placed after target)."""
    if target_date is None or projected_end_date is None or projected_end_date <= target_date:
        return 0, 0
    overrun_days = (projected_end_date - target_date).days
    minutes_after = sum(minutes for placed_date, minutes in placements if placed_date > target_date)
    return overrun_days, minutes_after


def _placement_satisfies_bound(
    *,
    placed_date: date,
    placed_start_min: int | None,
    bound: tuple[date, int | None] | None,
) -> bool:
    if bound is None:
        return True
    bound_date, bound_min = bound
    if placed_date < bound_date:
        return False
    if placed_date > bound_date:
        return True
    if bound_min is None or placed_start_min is None:
        return True
    return placed_start_min >= bound_min


def _detect_dag_cycle(
    tasks: tuple[DominoTaskInputDTO, ...],
    dependencies: tuple[DominoDependencyInputDTO, ...],
    task_index_by_id: dict[UUID, int],
) -> DominoViolationDTO | None:
    adj: dict[UUID, list[UUID]] = defaultdict(list)
    nodes: set[UUID] = {t.task_id for t in tasks}
    for dep in dependencies:
        if not dep.is_mandatory:
            continue
        if dep.predecessor_id == dep.successor_id:
            tid_str = str(dep.predecessor_id)
            return DominoViolationDTO(
                rule_code="DAG_CYCLE_DETECTED",
                field="dependencies",
                expected_bound="Thứ tự phụ thuộc không tạo vòng lặp",
                actual_value=f"{tid_str} -> {tid_str}",
                suggested_fix=f"Loại bỏ cạnh phụ thuộc tự thân tại nhiệm vụ '{tid_str}'.",
                task_index=task_index_by_id.get(dep.predecessor_id),
            )
        adj[dep.predecessor_id].append(dep.successor_id)
        nodes.add(dep.predecessor_id)
        nodes.add(dep.successor_id)

    for src_id in adj:
        adj[src_id].sort(key=str)

    color: dict[UUID, int] = dict.fromkeys(nodes, 0)  # 0=WHITE, 1=GRAY, 2=BLACK
    parent: dict[UUID, UUID | None] = {}

    def _dfs(u: UUID) -> list[UUID] | None:
        color[u] = 1
        for v in adj.get(u, ()):
            state = color.get(v, 0)
            if state == 1:
                cycle = [v, u]
                cur = parent.get(u)
                while cur is not None and cur != v:
                    cycle.append(cur)
                    cur = parent.get(cur)
                cycle.append(v)
                cycle.reverse()
                return cycle
            if state == 0:
                parent[v] = u
                found = _dfs(v)
                if found is not None:
                    return found
        color[u] = 2
        return None

    for node in sorted(nodes, key=str):
        if color[node] == 0:
            parent[node] = None
            cycle_nodes = _dfs(node)
            if cycle_nodes is not None:
                cycle_str = " -> ".join(str(n) for n in cycle_nodes)
                return DominoViolationDTO(
                    rule_code="DAG_CYCLE_DETECTED",
                    field="dependencies",
                    expected_bound="Thứ tự phụ thuộc không tạo vòng lặp",
                    actual_value=cycle_str,
                    suggested_fix=(
                        f"Phá vỡ chu trình phụ thuộc bằng cách gỡ ít nhất một cạnh trong: {cycle_str}."
                    ),
                    task_index=task_index_by_id.get(cycle_nodes[0]),
                )
    return None


def _collect_pinned_transitive_successors(
    start_uid: str,
    unit_succs: dict[str, set[str]],
    pinned_set: set[str],
) -> set[str]:
    if not pinned_set:
        return set()
    visited: set[str] = set()
    stack: list[str] = list(unit_succs.get(start_uid, ()))
    pinned_succs: set[str] = set()
    while stack:
        nxt = stack.pop()
        if nxt in visited:
            continue
        visited.add(nxt)
        if nxt in pinned_set:
            pinned_succs.add(nxt)
        stack.extend(unit_succs.get(nxt, ()))
    return pinned_succs


class DominoShiftEngine(DominoShiftEnginePort):
    """Pure Python deterministic Domino Shift Engine supporting Mode A, Mode B, DAG, DST, and Soft Overflow."""

    def compute_shift(self, request: DominoShiftRequestDTO) -> DominoShiftResultDTO:
        preferred = self._compute_shift(request)
        preferences = request.availability.preferences
        if not preferences.has_preferences or (
            preferred.status == "VALID" and not preferred.deadline_exceeded
        ):
            return preferred
        # Retry once without soft ranking, preserving the same availability and pinned blocks.
        chronological = self._compute_shift(
            replace(
                request,
                availability=replace(request.availability, preferences=preferences.chronological()),
            )
        )

        def cost(result: DominoShiftResultDTO) -> tuple[bool, bool, int, int, int]:
            return (
                result.status == "INVALID",
                result.deadline_exceeded,
                result.deadline_overrun_days,
                result.remaining_minutes_after_target,
                len(result.soft_overflow_warnings),
            )

        return min((preferred, chronological), key=cost)

    def _compute_shift(self, request: DominoShiftRequestDTO) -> DominoShiftResultDTO:
        tz = _resolve_zone(request.availability.timezone)
        task_by_id: dict[UUID, DominoTaskInputDTO] = {t.task_id: t for t in request.tasks}
        task_index_by_id: dict[UUID, int] = {t.task_id: idx for idx, t in enumerate(request.tasks)}

        prerequisites = {edge.predecessor_id for edge in request.dependencies if edge.is_mandatory}
        # 1. DAG cycle validation (always runs first)
        cycle_violation = _detect_dag_cycle(request.tasks, request.dependencies, task_index_by_id)
        if cycle_violation is not None:
            return DominoShiftResultDTO(
                status="INVALID",
                shifted_blocks=(),
                shifted_tasks=(),
                soft_overflow_warnings=(),
                violations=(cycle_violation,),
                available_days_shifted=0,
                total_shifted_minutes=0,
                projected_end_date=None,
                deadline_exceeded=False,
                protected_blocks_shifted=(),
            )

        # 2. Scope Filter & Fixed Occupancy
        base_state = _occupancy_from_intervals(request.occupied_intervals)

        eligible_units: list[_ShiftUnit] = []
        active_blocks_by_task: dict[UUID, list[DominoBlockInputDTO]] = defaultdict(list)
        fixed_planned_blocks_by_task: dict[UUID, list[DominoBlockInputDTO]] = defaultdict(list)
        fixed_task_end_bounds: dict[UUID, tuple[date, int | None]] = {}
        incomplete_fixed_dates: list[date] = []

        for blk in request.blocks:
            parent_task = task_by_id.get(blk.task_id)
            if parent_task is not None and parent_task.status.upper() in _INACTIVE_TASK_STATUSES:
                continue
            blk_status = blk.status.upper()
            if blk_status in _INACTIVE_BLOCK_STATUSES:
                continue

            active_blocks_by_task[blk.task_id].append(blk)

            orig_s = _utc_to_local_minute(blk.start_time, blk.block_date, tz)
            orig_e = _utc_to_local_minute(blk.end_time, blk.block_date, tz)
            if orig_s is not None and orig_e is not None and orig_e <= orig_s:
                orig_e += 1440
            has_times = orig_s is not None and orig_e is not None and orig_e > orig_s
            duration = max(
                1,
                int(blk.scheduled_duration_minutes)
                if blk.scheduled_duration_minutes > 0
                else (
                    (orig_e - orig_s)
                    if (orig_s is not None and orig_e is not None and orig_e > orig_s)
                    else (
                        parent_task.estimated_minutes
                        if parent_task and parent_task.estimated_minutes > 0
                        else 60
                    )
                ),
            )

            if blk_status == "PLANNED" and blk.block_date >= request.pause_start_date:
                title = parent_task.title if parent_task is not None else f"Block {blk.block_id}"
                eligible_units.append(
                    _ShiftUnit(
                        unit_id=f"block:{blk.block_id}",
                        priority=blk.task_id in prerequisites,
                        is_block=True,
                        block=blk,
                        task=parent_task,
                        task_id=blk.task_id,
                        task_index=task_index_by_id.get(blk.task_id, 0),
                        title=title,
                        sequence_in_task=blk.sequence_in_task,
                        orig_date=blk.block_date,
                        orig_start_min=orig_s if has_times else None,
                        orig_end_min=orig_e if has_times else None,
                        has_time_bounds=has_times,
                        duration_minutes=duration,
                        is_protected=bool(blk.is_protected),
                    )
                )
            else:
                # Fixed non-shifted block (pre-pause < pause_start_date or IN_PROGRESS)
                base_state.add_interval(
                    base_date=blk.block_date,
                    start_min=orig_s if has_times else None,
                    end_min=orig_e if has_times else None,
                    duration_minutes=duration,
                    counts_as_study=True,
                    is_roadmap_unit=True,
                )
                incomplete_fixed_dates.append(blk.block_date)
                if blk_status == "PLANNED":
                    fixed_planned_blocks_by_task[blk.task_id].append(blk)
                fixed_task_end_bounds[blk.task_id] = _advance_bound(
                    fixed_task_end_bounds.get(blk.task_id),
                    blk.block_date,
                    orig_e if has_times else None,
                )

        for idx, task in enumerate(request.tasks):
            if task.status.upper() in _INACTIVE_TASK_STATUSES:
                continue
            if active_blocks_by_task.get(task.task_id):
                continue
            if task.scheduled_date is None:
                # Backlog task — never shifted
                continue

            orig_s = _utc_to_local_minute(task.scheduled_start, task.scheduled_date, tz)
            orig_e = _utc_to_local_minute(task.scheduled_end, task.scheduled_date, tz)
            if orig_s is not None and orig_e is not None and orig_e <= orig_s:
                orig_e += 1440
            has_times = orig_s is not None and orig_e is not None and orig_e > orig_s
            duration = max(
                1,
                int(task.estimated_minutes)
                if task.estimated_minutes > 0
                else (
                    (orig_e - orig_s)
                    if (orig_s is not None and orig_e is not None and orig_e > orig_s)
                    else 60
                ),
            )

            if task.scheduled_date < request.pause_start_date:
                # Pre-pause overdue task — never shifted, preserved as fixed occupancy
                base_state.add_interval(
                    base_date=task.scheduled_date,
                    start_min=orig_s if has_times else None,
                    end_min=orig_e if has_times else None,
                    duration_minutes=duration,
                    counts_as_study=True,
                    is_roadmap_unit=True,
                )
                incomplete_fixed_dates.append(task.scheduled_date)
                fixed_task_end_bounds[task.task_id] = _advance_bound(
                    fixed_task_end_bounds.get(task.task_id),
                    task.scheduled_date,
                    orig_e if has_times else None,
                )
            else:
                eligible_units.append(
                    _ShiftUnit(
                        unit_id=f"task:{task.task_id}",
                        priority=task.task_id in prerequisites,
                        is_block=False,
                        block=None,
                        task=task,
                        task_id=task.task_id,
                        task_index=idx,
                        title=task.title,
                        sequence_in_task=0,
                        orig_date=task.scheduled_date,
                        orig_start_min=orig_s if has_times else None,
                        orig_end_min=orig_e if has_times else None,
                        has_time_bounds=has_times,
                        duration_minutes=duration,
                        is_protected=False,
                    )
                )

        if not eligible_units:
            proj_end = max(incomplete_fixed_dates) if incomplete_fixed_dates else None
            deadline_exceeded = bool(
                request.target_date is not None
                and proj_end is not None
                and proj_end > request.target_date
            )
            overrun_days, _ = _overrun_metrics(
                target_date=request.target_date,
                projected_end_date=proj_end,
                placements=[],
            )
            return DominoShiftResultDTO(
                status="VALID",
                shifted_blocks=(),
                shifted_tasks=(),
                soft_overflow_warnings=(),
                violations=(),
                available_days_shifted=0,
                total_shifted_minutes=0,
                projected_end_date=proj_end,
                deadline_exceeded=deadline_exceeded,
                protected_blocks_shifted=(),
                deadline_overrun_days=overrun_days,
            )

        # 3. Build unit-level DAG and Kahn topological sort with min-heap
        unit_by_id: dict[str, _ShiftUnit] = {u.unit_id: u for u in eligible_units}
        units_by_task: dict[UUID, list[_ShiftUnit]] = defaultdict(list)
        for u in eligible_units:
            units_by_task[u.task_id].append(u)
        for tid in units_by_task:
            units_by_task[tid].sort(
                key=lambda u: (
                    u.sequence_in_task,
                    u.orig_date,
                    u.orig_start_min if u.orig_start_min is not None else -1,
                    u.unit_id,
                )
            )

        unit_succs: dict[str, set[str]] = defaultdict(set)
        unit_preds: dict[str, set[str]] = defaultdict(set)
        fixed_pred_bounds: dict[str, tuple[date, int | None]] = {}

        # Intra-task sequence edges
        for tid, task_units in units_by_task.items():
            if tid in fixed_task_end_bounds and task_units:
                first_uid = task_units[0].unit_id
                fixed_pred_bounds[first_uid] = _advance_bound(
                    fixed_pred_bounds.get(first_uid),
                    fixed_task_end_bounds[tid][0],
                    fixed_task_end_bounds[tid][1],
                )
            for i in range(len(task_units) - 1):
                u_prev = task_units[i].unit_id
                u_next = task_units[i + 1].unit_id
                unit_succs[u_prev].add(u_next)
                unit_preds[u_next].add(u_prev)

        # Cross-task mandatory dependency edges
        for dep in request.dependencies:
            if not dep.is_mandatory:
                continue
            succ_units = units_by_task.get(dep.successor_id)
            if not succ_units:
                continue
            pred_units = units_by_task.get(dep.predecessor_id)
            if pred_units:
                u_prev = pred_units[-1].unit_id
                u_next = succ_units[0].unit_id
                unit_succs[u_prev].add(u_next)
                unit_preds[u_next].add(u_prev)
            elif dep.predecessor_id in fixed_task_end_bounds:
                first_uid = succ_units[0].unit_id
                b_date, b_min = fixed_task_end_bounds[dep.predecessor_id]
                fixed_pred_bounds[first_uid] = _advance_bound(
                    fixed_pred_bounds.get(first_uid),
                    b_date,
                    b_min,
                )

        in_degree: dict[str, int] = {u.unit_id: len(unit_preds[u.unit_id]) for u in eligible_units}
        heap: list[tuple[date, int, int, str]] = []
        for u in eligible_units:
            if in_degree[u.unit_id] == 0:
                heapq.heappush(
                    heap,
                    (
                        u.orig_date,
                        u.orig_start_min if u.orig_start_min is not None else -1,
                        u.sequence_in_task,
                        u.unit_id,
                    ),
                )

        topo_units: list[_ShiftUnit] = []
        while heap:
            _, _, _, uid = heapq.heappop(heap)
            topo_units.append(unit_by_id[uid])
            for nxt_id in sorted(unit_succs[uid]):
                in_degree[nxt_id] -= 1
                if in_degree[nxt_id] == 0:
                    nu = unit_by_id[nxt_id]
                    heapq.heappush(
                        heap,
                        (
                            nu.orig_date,
                            nu.orig_start_min if nu.orig_start_min is not None else -1,
                            nu.sequence_in_task,
                            nu.unit_id,
                        ),
                    )

        # 4. Mode anchor, excluded range & availability normalization
        availability = request.availability
        slots_by_weekday = _normalize_slots_by_weekday(availability.slots_by_weekday)

        if request.mode == "PAUSE":
            anchor_date = request.pause_end_date + timedelta(days=1)
            excluded_range: tuple[date, date] | None = (
                request.pause_start_date,
                request.pause_end_date,
            )
        else:
            anchor_date = request.current_local_date
            excluded_range = None
        # Only resumes start on the current day, where part of the day may already be gone.
        elapsed_min = None if request.mode == "PAUSE" else request.current_local_minute

        horizon_end = anchor_date + timedelta(days=max(0, int(request.horizon_days)))

        # 5. ON_TIME_RESUME clean check & affected subset determination
        pinned_set: set[str] = set()
        if request.mode == "ON_TIME_RESUME":
            invalid_ids, clean_placements = self._check_on_time_resume_validity(
                topo_units=topo_units,
                base_state=base_state,
                anchor_date=anchor_date,
                availability=availability,
                slots_by_weekday=slots_by_weekday,
                unit_preds=unit_preds,
                fixed_pred_bounds=fixed_pred_bounds,
                preserve_original_order=request.preserve_original_order,
                elapsed_min=elapsed_min,
            )
            if not invalid_ids:
                return self._build_result(
                    request=request,
                    tz=tz,
                    topo_units=topo_units,
                    placements=clean_placements,
                    soft_overflow_warnings=(),
                    task_by_id=task_by_id,
                    fixed_planned_blocks_by_task=fixed_planned_blocks_by_task,
                    incomplete_fixed_dates=incomplete_fixed_dates,
                    slots_by_weekday=slots_by_weekday,
                )
            # Pin all valid unaffected units; re-allocate affected units + their DAG dependents
            pinned_set = {u.unit_id for u in topo_units if u.unit_id not in invalid_ids}
        else:
            # Pin eligible protected blocks that are statically feasible at their original position
            pin_state = base_state.clone()
            for u in topo_units:
                if not u.is_protected:
                    continue
                if self._can_place_at_original(
                    unit=u,
                    state=pin_state,
                    anchor_date=anchor_date,
                    excluded_range=excluded_range,
                    availability=availability,
                    slots_by_weekday=slots_by_weekday,
                    pred_bound=fixed_pred_bounds.get(u.unit_id),
                    elapsed_min=elapsed_min,
                ):
                    pinned_set.add(u.unit_id)
                    pin_state.add_interval(
                        base_date=u.orig_date,
                        start_min=u.orig_start_min,
                        end_min=u.orig_end_min,
                        duration_minutes=u.duration_minutes,
                        counts_as_study=True,
                        is_roadmap_unit=True,
                    )

        # 6. Allocation loop with exact DAG-protected pinning convergence
        final_placements: dict[str, _UnitPlacement] = {}
        final_warnings: list[DominoSoftOverflowWarningDTO] = []

        while True:
            state = base_state.clone()
            for u in topo_units:
                if u.unit_id in pinned_set:
                    state.add_interval(
                        base_date=u.orig_date,
                        start_min=u.orig_start_min,
                        end_min=u.orig_end_min,
                        duration_minutes=u.duration_minutes,
                        counts_as_study=True,
                        is_roadmap_unit=True,
                    )

            placements: dict[str, _UnitPlacement] = {}
            warnings: list[DominoSoftOverflowWarningDTO] = []
            unpin_due_to_dag: set[str] = set()
            infeasible_violation: DominoViolationDTO | None = None
            order_floor: date | None = None

            for u in topo_units:
                pred_bound = fixed_pred_bounds.get(u.unit_id)
                for pred_uid in unit_preds[u.unit_id]:
                    p_place = placements.get(pred_uid)
                    if p_place is not None:
                        pred_bound = _advance_bound(
                            pred_bound,
                            p_place.new_date,
                            p_place.new_end_min,
                        )
                # Protected blocks are explicit learner anchors: they are exempt from the order
                # floor (but still raise it for the units that follow).
                if (
                    request.preserve_original_order
                    and order_floor is not None
                    and not u.is_protected
                ):
                    pred_bound = _advance_bound(pred_bound, order_floor, None)

                if u.unit_id in pinned_set:
                    if not _placement_satisfies_bound(
                        placed_date=u.orig_date,
                        placed_start_min=u.orig_start_min,
                        bound=pred_bound,
                    ):
                        unpin_due_to_dag.add(u.unit_id)
                    placements[u.unit_id] = _UnitPlacement(
                        new_date=u.orig_date,
                        new_start_min=u.orig_start_min,
                        new_end_min=u.orig_end_min,
                        overflow_minutes=0,
                    )
                    order_floor = _max_date(order_floor, u.orig_date)
                    continue

                # For PAUSE and LATE_RESUME, keep far-future valid unaffected units in place
                if request.mode in ("PAUSE", "LATE_RESUME") and self._can_place_at_original(
                    unit=u,
                    state=state,
                    anchor_date=anchor_date,
                    excluded_range=excluded_range,
                    availability=availability,
                    slots_by_weekday=slots_by_weekday,
                    pred_bound=pred_bound,
                    elapsed_min=elapsed_min,
                ):
                    placements[u.unit_id] = _UnitPlacement(
                        new_date=u.orig_date,
                        new_start_min=u.orig_start_min,
                        new_end_min=u.orig_end_min,
                        overflow_minutes=0,
                    )
                    state.add_interval(
                        base_date=u.orig_date,
                        start_min=u.orig_start_min,
                        end_min=u.orig_end_min,
                        duration_minutes=u.duration_minutes,
                        counts_as_study=True,
                        is_roadmap_unit=True,
                    )
                    order_floor = _max_date(order_floor, u.orig_date)
                    continue

                # Compute earliest allowed search date and minute. Only an early resume may pull
                # work ahead of its original day (to fill the days the learner came back for);
                # every other mode only ever pushes work later.
                if request.mode == "EARLY_RESUME":
                    search_start_date = anchor_date
                else:
                    search_start_date = max(anchor_date, u.orig_date)

                search_earliest_min: int | None = None
                if pred_bound is not None:
                    b_date, b_min = pred_bound
                    if b_date > search_start_date:
                        search_start_date = b_date
                        search_earliest_min = b_min
                    elif b_date == search_start_date:
                        search_earliest_min = b_min
                if elapsed_min is not None and search_start_date == anchor_date:
                    search_earliest_min = max(
                        search_earliest_min or 0, elapsed_min + RESUME_LEAD_MINUTES
                    )

                allocated = self._allocate_unit(
                    unit=u,
                    state=state,
                    earliest_date=search_start_date,
                    earliest_min_on_date=search_earliest_min,
                    horizon_end=horizon_end,
                    excluded_range=excluded_range,
                    availability=availability,
                    slots_by_weekday=slots_by_weekday,
                )
                if allocated is None:
                    pinned_succs = _collect_pinned_transitive_successors(
                        u.unit_id, unit_succs, pinned_set
                    )
                    if pinned_succs:
                        unpin_due_to_dag.update(pinned_succs)
                    infeasible_violation = DominoViolationDTO(
                        rule_code="NO_AVAILABLE_SLOT_IN_HORIZON",
                        field="scheduled_date",
                        expected_bound=(
                            f"Tìm được khung giờ rảnh cho '{u.title}' ({u.duration_minutes} phút) "
                            f"trong phạm vi {request.horizon_days} ngày (tới {horizon_end.isoformat()})"
                        ),
                        actual_value=(
                            f"Không còn khung giờ khả dụng từ {search_start_date.isoformat()} "
                            f"đến {horizon_end.isoformat()}"
                        ),
                        suggested_fix=(
                            "Mở rộng khung giờ học hoặc hạn mức ngày trong Lịch rảnh, hoặc giảm thời lượng nhiệm vụ."
                        ),
                        task_index=u.task_index,
                    )
                    break

                placements[u.unit_id] = allocated
                order_floor = _max_date(order_floor, allocated.new_date)
                state.add_interval(
                    base_date=allocated.new_date,
                    start_min=allocated.new_start_min,
                    end_min=allocated.new_end_min,
                    duration_minutes=u.duration_minutes,
                    counts_as_study=True,
                    is_roadmap_unit=True,
                )
                if allocated.overflow_minutes > 0:
                    warnings.append(
                        DominoSoftOverflowWarningDTO(
                            task_index=u.task_index,
                            task_id=u.task_id,
                            task_title=u.title,
                            scheduled_date=allocated.new_date,
                            overflow_minutes=allocated.overflow_minutes,
                            message=(
                                f"Nhiệm vụ cuối ngày '{u.title}' ({allocated.new_date.isoformat()}) "
                                f"tràn {allocated.overflow_minutes} phút sau mốc kết thúc khung giờ rảnh "
                                "(<= 30 phút). Cần xác nhận tràn giờ nhẹ trước khi áp dụng."
                            ),
                        )
                    )

            if infeasible_violation is not None:
                if unpin_due_to_dag:
                    pinned_set -= unpin_due_to_dag
                    continue
                return DominoShiftResultDTO(
                    status="INVALID",
                    shifted_blocks=(),
                    shifted_tasks=(),
                    soft_overflow_warnings=(),
                    violations=(infeasible_violation,),
                    available_days_shifted=0,
                    total_shifted_minutes=0,
                    projected_end_date=None,
                    deadline_exceeded=False,
                    protected_blocks_shifted=(),
                )

            if unpin_due_to_dag:
                pinned_set -= unpin_due_to_dag
                continue

            final_placements = placements
            final_warnings = warnings
            break

        return self._build_result(
            request=request,
            tz=tz,
            topo_units=topo_units,
            placements=final_placements,
            soft_overflow_warnings=tuple(final_warnings),
            task_by_id=task_by_id,
            fixed_planned_blocks_by_task=fixed_planned_blocks_by_task,
            incomplete_fixed_dates=incomplete_fixed_dates,
            slots_by_weekday=slots_by_weekday,
        )

    def find_earliest_slot(
        self, request: DominoSlotSearchRequestDTO
    ) -> DominoSlotPlacementDTO | None:
        """Earliest timed placement for one new unit, honoring availability, daily caps, other
        roadmaps and external calendars exactly like Domino Shift re-allocation does."""
        duration = max(1, int(request.duration_minutes))
        tz = _resolve_zone(request.availability.timezone)
        unit = _ShiftUnit(
            unit_id="slot-search",
            is_block=True,
            block=None,
            task=None,
            task_id=UUID(int=0),
            task_index=0,
            title="slot-search",
            sequence_in_task=1,
            orig_date=request.earliest_date,
            orig_start_min=0,
            orig_end_min=duration,
            has_time_bounds=True,
            duration_minutes=duration,
            is_protected=False,
        )
        placement = self._allocate_unit(
            unit=unit,
            state=_occupancy_from_intervals(request.occupied_intervals),
            earliest_date=request.earliest_date,
            earliest_min_on_date=request.earliest_minute_on_first_day,
            horizon_end=request.earliest_date + timedelta(days=max(0, int(request.horizon_days))),
            excluded_range=None,
            availability=request.availability,
            slots_by_weekday=_normalize_slots_by_weekday(request.availability.slots_by_weekday),
        )
        if placement is None or placement.new_start_min is None or placement.new_end_min is None:
            return None
        if placement.overflow_minutes > 0 and not request.allow_soft_overflow:
            return None
        return DominoSlotPlacementDTO(
            block_date=placement.new_date,
            start_time=_local_date_minute_to_utc(placement.new_date, placement.new_start_min, tz),
            end_time=_local_date_minute_to_utc(placement.new_date, placement.new_end_min, tz),
            overflow_minutes=placement.overflow_minutes,
        )

    def _effective_mode_a_cap(
        self, day_date: date, availability: DominoAvailabilityInputDTO
    ) -> int:
        weekday = day_date.weekday()
        if weekday in availability.disabled_weekdays:
            return 0
        quota = availability.daily_quota_minutes.get(
            weekday, availability.default_daily_quota_minutes
        )
        if availability.daily_workload_cap_minutes is not None:
            return max(0, min(int(quota), int(availability.daily_workload_cap_minutes)))
        return max(0, int(quota))

    def _is_available_study_day(
        self,
        day_date: date,
        availability: DominoAvailabilityInputDTO,
        slots_by_weekday: dict[int, tuple[tuple[int, int], ...]],
    ) -> bool:
        weekday = day_date.weekday()
        if weekday in availability.disabled_weekdays:
            return False
        if availability.mode == "MODE_B":
            if (
                availability.daily_workload_cap_minutes is not None
                and availability.daily_workload_cap_minutes <= 0
            ):
                return False
            return bool(slots_by_weekday.get(weekday))
        return self._effective_mode_a_cap(day_date, availability) > 0

    def _can_place_at_original(
        self,
        *,
        unit: _ShiftUnit,
        state: _OccupancyState,
        anchor_date: date,
        excluded_range: tuple[date, date] | None,
        availability: DominoAvailabilityInputDTO,
        slots_by_weekday: dict[int, tuple[tuple[int, int], ...]],
        pred_bound: tuple[date, int | None] | None,
        elapsed_min: int | None = None,
    ) -> bool:
        d = unit.orig_date
        if d < anchor_date:
            return False
        if (
            elapsed_min is not None
            and d == anchor_date
            and unit.orig_start_min is not None
            and unit.orig_start_min < elapsed_min
        ):
            return False
        if excluded_range is not None and excluded_range[0] <= d <= excluded_range[1]:
            return False
        if d.weekday() in availability.disabled_weekdays:
            return False
        if not _placement_satisfies_bound(
            placed_date=d,
            placed_start_min=unit.orig_start_min,
            bound=pred_bound,
        ):
            return False

        used = state.study_minutes_by_date.get(d, 0)
        if availability.mode == "MODE_A":
            cap = self._effective_mode_a_cap(d, availability)
            if used + unit.duration_minutes > cap:
                return False
            if (
                unit.has_time_bounds
                and unit.orig_start_min is not None
                and unit.orig_end_min is not None
            ):
                day_occ = state.combined_timed_for_day(d)
                if _has_overlap(unit.orig_start_min, unit.orig_end_min, day_occ):
                    return False
            return True

        # Mode B
        if (
            availability.daily_workload_cap_minutes is not None
            and used + unit.duration_minutes > availability.daily_workload_cap_minutes
        ):
            return False
        if not unit.has_time_bounds or unit.orig_start_min is None or unit.orig_end_min is None:
            return False
        day_slots = slots_by_weekday.get(d.weekday(), ())
        if not any(
            slot_s <= unit.orig_start_min and unit.orig_end_min <= slot_e
            for slot_s, slot_e in day_slots
        ):
            return False
        day_occ = state.combined_timed_for_day(d)
        return not _has_overlap(unit.orig_start_min, unit.orig_end_min, day_occ)

    def _check_on_time_resume_validity(
        self,
        *,
        topo_units: list[_ShiftUnit],
        base_state: _OccupancyState,
        anchor_date: date,
        availability: DominoAvailabilityInputDTO,
        slots_by_weekday: dict[int, tuple[tuple[int, int], ...]],
        unit_preds: dict[str, set[str]],
        fixed_pred_bounds: dict[str, tuple[date, int | None]],
        preserve_original_order: bool = True,
        elapsed_min: int | None = None,
    ) -> tuple[set[str], dict[str, _UnitPlacement]]:
        check_state = base_state.clone()
        invalid_ids: set[str] = set()
        placements: dict[str, _UnitPlacement] = {}
        order_floor: date | None = None

        for u in topo_units:
            if any(p in invalid_ids for p in unit_preds[u.unit_id]):
                invalid_ids.add(u.unit_id)
                continue

            pred_bound = fixed_pred_bounds.get(u.unit_id)
            for p_uid in unit_preds[u.unit_id]:
                p_place = placements.get(p_uid)
                if p_place is not None:
                    pred_bound = _advance_bound(pred_bound, p_place.new_date, p_place.new_end_min)
            if preserve_original_order and order_floor is not None and not u.is_protected:
                pred_bound = _advance_bound(pred_bound, order_floor, None)

            if self._can_place_at_original(
                unit=u,
                state=check_state,
                anchor_date=anchor_date,
                excluded_range=None,
                availability=availability,
                slots_by_weekday=slots_by_weekday,
                pred_bound=pred_bound,
                elapsed_min=elapsed_min,
            ):
                placements[u.unit_id] = _UnitPlacement(
                    new_date=u.orig_date,
                    new_start_min=u.orig_start_min,
                    new_end_min=u.orig_end_min,
                    overflow_minutes=0,
                )
                check_state.add_interval(
                    base_date=u.orig_date,
                    start_min=u.orig_start_min,
                    end_min=u.orig_end_min,
                    duration_minutes=u.duration_minutes,
                    counts_as_study=True,
                    is_roadmap_unit=True,
                )
                order_floor = _max_date(order_floor, u.orig_date)
            else:
                invalid_ids.add(u.unit_id)

        return invalid_ids, placements

    def _allocate_unit(
        self,
        *,
        unit: _ShiftUnit,
        state: _OccupancyState,
        earliest_date: date,
        earliest_min_on_date: int | None,
        horizon_end: date,
        excluded_range: tuple[date, date] | None,
        availability: DominoAvailabilityInputDTO,
        slots_by_weekday: dict[int, tuple[tuple[int, int], ...]],
    ) -> _UnitPlacement | None:
        if availability.mode == "MODE_B":
            return self._allocate_mode_b(
                unit=unit,
                state=state,
                earliest_date=earliest_date,
                earliest_min_on_date=earliest_min_on_date,
                horizon_end=horizon_end,
                excluded_range=excluded_range,
                availability=availability,
                slots_by_weekday=slots_by_weekday,
            )
        return self._allocate_mode_a(
            unit=unit,
            state=state,
            earliest_date=earliest_date,
            earliest_min_on_date=earliest_min_on_date,
            horizon_end=horizon_end,
            excluded_range=excluded_range,
            availability=availability,
        )

    def _allocate_mode_a(
        self,
        *,
        unit: _ShiftUnit,
        state: _OccupancyState,
        earliest_date: date,
        earliest_min_on_date: int | None,
        horizon_end: date,
        excluded_range: tuple[date, date] | None,
        availability: DominoAvailabilityInputDTO,
    ) -> _UnitPlacement | None:
        win_s = (
            availability.allowed_window_start_minute
            if availability.allowed_window_start_minute is not None
            else DEFAULT_ALLOWED_WINDOW_START_MINUTE
        )
        win_e = (
            availability.allowed_window_end_minute
            if availability.allowed_window_end_minute is not None
            else DEFAULT_ALLOWED_WINDOW_END_MINUTE
        )
        if win_e <= win_s:
            win_s = DEFAULT_ALLOWED_WINDOW_START_MINUTE
            win_e = DEFAULT_ALLOWED_WINDOW_END_MINUTE

        cur_day = earliest_date
        while cur_day <= horizon_end:
            if excluded_range is not None and excluded_range[0] <= cur_day <= excluded_range[1]:
                cur_day += timedelta(days=1)
                continue
            cap = self._effective_mode_a_cap(cur_day, availability)
            if cap <= 0:
                cur_day += timedelta(days=1)
                continue
            used = state.study_minutes_by_date.get(cur_day, 0)
            if used + unit.duration_minutes > cap:
                cur_day += timedelta(days=1)
                continue

            if unit.has_time_bounds:
                day_earliest = (
                    earliest_min_on_date
                    if (cur_day == earliest_date and earliest_min_on_date is not None)
                    else 0
                )
                day_occ = state.combined_timed_for_day(cur_day)
                configured = availability.preferences.on_day(cur_day.weekday())
                bounds = [(w.start, w.end) for w in configured] or [(win_s, win_e)]
                free_segs = _subtract_intervals(bounds, day_occ, earliest_min=day_earliest)
                free_segs = availability.preferences.rank(
                    free_segs,
                    cur_day.weekday(),
                    unit.duration_minutes,
                    priority=unit.priority or unit.is_protected,
                )
                for seg_s, seg_e in free_segs:
                    if seg_e - seg_s >= unit.duration_minutes:
                        return _UnitPlacement(
                            new_date=cur_day,
                            new_start_min=seg_s,
                            new_end_min=seg_s + unit.duration_minutes,
                            overflow_minutes=0,
                        )
                cur_day += timedelta(days=1)
                continue

            return _UnitPlacement(
                new_date=cur_day,
                new_start_min=None,
                new_end_min=None,
                overflow_minutes=0,
            )

        return None

    def _allocate_mode_b(
        self,
        *,
        unit: _ShiftUnit,
        state: _OccupancyState,
        earliest_date: date,
        earliest_min_on_date: int | None,
        horizon_end: date,
        excluded_range: tuple[date, date] | None,
        availability: DominoAvailabilityInputDTO,
        slots_by_weekday: dict[int, tuple[tuple[int, int], ...]],
    ) -> _UnitPlacement | None:
        duration = unit.duration_minutes
        workload_cap = availability.daily_workload_cap_minutes

        # Pass 1: zero-overflow preferred across the entire horizon
        cur_day = earliest_date
        while cur_day <= horizon_end:
            if excluded_range is not None and excluded_range[0] <= cur_day <= excluded_range[1]:
                cur_day += timedelta(days=1)
                continue
            weekday = cur_day.weekday()
            if weekday in availability.disabled_weekdays:
                cur_day += timedelta(days=1)
                continue
            day_slots = slots_by_weekday.get(weekday, ())
            if not day_slots:
                cur_day += timedelta(days=1)
                continue
            if (
                workload_cap is not None
                and state.study_minutes_by_date.get(cur_day, 0) + duration > workload_cap
            ):
                cur_day += timedelta(days=1)
                continue

            day_earliest = (
                earliest_min_on_date
                if (cur_day == earliest_date and earliest_min_on_date is not None)
                else 0
            )
            day_occ = state.combined_timed_for_day(cur_day)
            free_segs = _subtract_intervals(day_slots, day_occ, earliest_min=day_earliest)
            free_segs = availability.preferences.rank(
                free_segs, weekday, duration, priority=unit.priority or unit.is_protected
            )
            for seg_s, seg_e in free_segs:
                if seg_e - seg_s >= duration:
                    return _UnitPlacement(
                        new_date=cur_day,
                        new_start_min=seg_s,
                        new_end_min=seg_s + duration,
                        overflow_minutes=0,
                    )

            cur_day += timedelta(days=1)

        # Pass 2: Soft Overflow (<= 30m) on the last slot of the earliest available day.
        # TODO(spec): SRS BUSR-04 does not say whether a <=30m overflow today should beat a
        # zero-overflow slot many days later; we keep "zero-overflow anywhere in horizon first".
        cur_day = earliest_date
        while cur_day <= horizon_end:
            if excluded_range is not None and excluded_range[0] <= cur_day <= excluded_range[1]:
                cur_day += timedelta(days=1)
                continue
            weekday = cur_day.weekday()
            if weekday in availability.disabled_weekdays:
                cur_day += timedelta(days=1)
                continue
            day_slots = slots_by_weekday.get(weekday, ())
            if not day_slots:
                cur_day += timedelta(days=1)
                continue
            if (
                workload_cap is not None
                and state.study_minutes_by_date.get(cur_day, 0) + duration > workload_cap
            ):
                cur_day += timedelta(days=1)
                continue

            last_s, last_e = day_slots[-1]
            day_earliest = (
                earliest_min_on_date
                if (cur_day == earliest_date and earliest_min_on_date is not None)
                else 0
            )
            day_occ = state.combined_timed_for_day(cur_day)
            tail_free = _subtract_intervals([(last_s, last_e)], day_occ, earliest_min=day_earliest)
            if tail_free:
                seg_s, seg_e = tail_free[-1]
                if seg_e == last_e:
                    cand_s = seg_s
                    cand_e = cand_s + duration
                    overflow = cand_e - last_e
                    if 0 < overflow <= SOFT_OVERFLOW_MAX_MINUTES:
                        has_later_same_day = any(
                            occ_s >= cand_s and occ_s < 1440 for occ_s, _ in day_occ
                        )
                        has_later_allocated = any(
                            alloc_s >= cand_s
                            for alloc_s, _ in state.allocated_intervals.get(cur_day, ())
                        )
                        if (
                            not has_later_same_day
                            and not has_later_allocated
                            and not _has_overlap(cand_s, cand_e, day_occ)
                        ):
                            return _UnitPlacement(
                                new_date=cur_day,
                                new_start_min=cand_s,
                                new_end_min=cand_e,
                                overflow_minutes=overflow,
                            )

            cur_day += timedelta(days=1)

        return None

    def _count_available_days_between(
        self,
        d1: date,
        d2: date,
        availability: DominoAvailabilityInputDTO,
        slots_by_weekday: dict[int, tuple[tuple[int, int], ...]],
    ) -> int:
        if d1 == d2:
            return 0
        lo, hi = (d1, d2) if d1 < d2 else (d2, d1)
        count = 0
        cur = lo
        while cur < hi:
            if self._is_available_study_day(cur, availability, slots_by_weekday):
                count += 1
            cur += timedelta(days=1)
        return count

    def _build_result(
        self,
        *,
        request: DominoShiftRequestDTO,
        tz: ZoneInfo,
        topo_units: list[_ShiftUnit],
        placements: dict[str, _UnitPlacement],
        soft_overflow_warnings: tuple[DominoSoftOverflowWarningDTO, ...],
        task_by_id: dict[UUID, DominoTaskInputDTO],
        fixed_planned_blocks_by_task: dict[UUID, list[DominoBlockInputDTO]],
        incomplete_fixed_dates: list[date],
        slots_by_weekday: dict[int, tuple[tuple[int, int], ...]],
    ) -> DominoShiftResultDTO:
        shifted_blocks: list[ShiftedBlockPlanDTO] = []
        shifted_tasks: list[ShiftedTaskPlanDTO] = []
        protected_blocks_shifted: list[UUID] = []

        blocks_by_task_plan: dict[UUID, list[ShiftedBlockPlanDTO]] = defaultdict(list)
        total_shifted_minutes = 0
        max_available_days_shifted = 0
        all_incomplete_dates: list[date] = list(incomplete_fixed_dates)

        for u in topo_units:
            place = placements[u.unit_id]
            all_incomplete_dates.append(place.new_date)

            new_start_dt = (
                _local_date_minute_to_utc(place.new_date, place.new_start_min, tz)
                if place.new_start_min is not None
                else None
            )
            new_end_dt = (
                _local_date_minute_to_utc(place.new_date, place.new_end_min, tz)
                if place.new_end_min is not None
                else None
            )

            if u.is_block and u.block is not None:
                blk = u.block
                changed = (
                    place.new_date != blk.block_date
                    or new_start_dt != blk.start_time
                    or new_end_dt != blk.end_time
                )
                plan = ShiftedBlockPlanDTO(
                    block_id=blk.block_id,
                    task_id=blk.task_id,
                    old_date=blk.block_date,
                    new_date=place.new_date,
                    old_start=blk.start_time,
                    new_start=new_start_dt,
                    old_end=blk.end_time,
                    new_end=new_end_dt,
                    duration_minutes=u.duration_minutes,
                    was_protected=u.is_protected,
                    changed=changed,
                )
                shifted_blocks.append(plan)
                blocks_by_task_plan[blk.task_id].append(plan)
                if changed:
                    total_shifted_minutes += u.duration_minutes
                    avail_dist = self._count_available_days_between(
                        blk.block_date,
                        place.new_date,
                        request.availability,
                        slots_by_weekday,
                    )
                    if avail_dist > max_available_days_shifted:
                        max_available_days_shifted = avail_dist
                    if u.is_protected:
                        protected_blocks_shifted.append(blk.block_id)
            elif u.task is not None:
                task = u.task
                changed = (
                    place.new_date != task.scheduled_date
                    or new_start_dt != task.scheduled_start
                    or new_end_dt != task.scheduled_end
                )
                shifted_tasks.append(
                    ShiftedTaskPlanDTO(
                        task_id=task.task_id,
                        old_date=task.scheduled_date,
                        new_date=place.new_date,
                        old_start=task.scheduled_start,
                        new_start=new_start_dt,
                        old_end=task.scheduled_end,
                        new_end=new_end_dt,
                        duration_minutes=u.duration_minutes,
                        changed=changed,
                    )
                )
                if changed:
                    total_shifted_minutes += u.duration_minutes
                    if task.scheduled_date is not None:
                        avail_dist = self._count_available_days_between(
                            task.scheduled_date,
                            place.new_date,
                            request.availability,
                            slots_by_weekday,
                        )
                        if avail_dist > max_available_days_shifted:
                            max_available_days_shifted = avail_dist

        # Multi-block task synchronization for tasks that had eligible blocks
        for tid, blk_plans in blocks_by_task_plan.items():
            parent_task = task_by_id.get(tid)
            fixed_blks = fixed_planned_blocks_by_task.get(tid, ())

            combined_entries: list[tuple[date, datetime | None, datetime | None, int]] = [
                (bp.new_date, bp.new_start, bp.new_end, bp.duration_minutes) for bp in blk_plans
            ]
            for fb in fixed_blks:
                combined_entries.append(
                    (
                        fb.block_date,
                        fb.start_time,
                        fb.end_time,
                        max(1, int(fb.scheduled_duration_minutes)),
                    )
                )

            agg_new_date = min(entry[0] for entry in combined_entries)
            same_day_starts = [
                entry[1]
                for entry in combined_entries
                if entry[0] == agg_new_date and entry[1] is not None
            ]
            same_day_ends = [
                entry[2]
                for entry in combined_entries
                if entry[0] == agg_new_date and entry[2] is not None
            ]
            agg_new_start = min(same_day_starts) if same_day_starts else None
            agg_new_end = max(same_day_ends) if same_day_ends else None
            agg_duration = sum(entry[3] for entry in combined_entries)

            old_date = (
                parent_task.scheduled_date if parent_task is not None else blk_plans[0].old_date
            )
            old_start = (
                parent_task.scheduled_start if parent_task is not None else blk_plans[0].old_start
            )
            old_end = parent_task.scheduled_end if parent_task is not None else blk_plans[0].old_end

            any_block_changed = any(bp.changed for bp in blk_plans)
            task_changed = any_block_changed or (
                parent_task is not None
                and (
                    agg_new_date != parent_task.scheduled_date
                    or agg_new_start != parent_task.scheduled_start
                    or agg_new_end != parent_task.scheduled_end
                )
            )
            shifted_tasks.append(
                ShiftedTaskPlanDTO(
                    task_id=tid,
                    old_date=old_date,
                    new_date=agg_new_date,
                    old_start=old_start,
                    new_start=agg_new_start,
                    old_end=old_end,
                    new_end=agg_new_end,
                    duration_minutes=agg_duration,
                    changed=task_changed,
                )
            )

        projected_end_date = max(all_incomplete_dates) if all_incomplete_dates else None
        deadline_exceeded = bool(
            request.target_date is not None
            and projected_end_date is not None
            and projected_end_date > request.target_date
        )

        overrun_days, minutes_after_target = _overrun_metrics(
            target_date=request.target_date,
            projected_end_date=projected_end_date,
            placements=[(placements[u.unit_id].new_date, u.duration_minutes) for u in topo_units],
        )

        status: Literal["VALID", "SOFT_OVERFLOW", "INVALID"] = (
            "SOFT_OVERFLOW" if soft_overflow_warnings else "VALID"
        )

        return DominoShiftResultDTO(
            status=status,
            shifted_blocks=tuple(shifted_blocks),
            shifted_tasks=tuple(shifted_tasks),
            soft_overflow_warnings=soft_overflow_warnings,
            violations=(),
            available_days_shifted=max_available_days_shifted,
            total_shifted_minutes=total_shifted_minutes,
            projected_end_date=projected_end_date,
            deadline_exceeded=deadline_exceeded,
            protected_blocks_shifted=tuple(protected_blocks_shifted),
            deadline_overrun_days=overrun_days,
            remaining_minutes_after_target=minutes_after_target,
        )


__all__ = ["DominoShiftEngine", "SOFT_OVERFLOW_MAX_MINUTES"]
