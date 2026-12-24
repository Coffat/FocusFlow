"""Application orchestrator bridging Planning, Availability, DominoShiftEngine, UC-12 Gate, and Execution Sync."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from src.account.public_api import (
    AvailabilityQueryPort,
    CalendarConnectionQueryPort,
)
from src.evaluation.public_api import (
    DominoAvailabilityInputDTO,
    DominoBlockInputDTO,
    DominoDependencyInputDTO,
    DominoOccupiedIntervalDTO,
    DominoShiftEnginePort,
    DominoShiftMode,
    DominoShiftRequestDTO,
    DominoShiftResultDTO,
    DominoSlotWindowDTO,
    DominoTaskInputDTO,
    create_domino_shift_engine,
)
from src.execution.public_api import (
    DominoTaskScheduleUpdateDTO,
    ExecutionScheduleSyncPort,
    ExistingScheduledTaskDTO,
    ExistingTaskDependencyDTO,
)
from src.planning.application.ports.schedule_block_repository_port import (
    ScheduleBlockRepositoryPort,
)
from src.planning.application.services.effective_availability_service import (
    EffectiveAvailabilityResultDTO,
    GetEffectiveAvailabilityUseCase,
)
from src.planning.application.services.existing_schedule_occupancy import (
    expand_existing_schedule_occupancy,
)
from src.planning.application.services.repo_lock import call_for_update
from src.planning.application.services.validation_gate.tier2_deterministic import (
    run_tier2_gate,
)
from src.planning.domain.exceptions.planning_exceptions import (
    ProposalValidationGateError,
    SoftOverflowConfirmationRequiredError,
)
from src.planning.domain.models.roadmap import Roadmap
from src.planning.domain.models.schedule import OfficialSchedule
from src.planning.domain.models.schedule_block import ScheduleBlock
from src.planning.domain.services.validation_types import (
    WEEKDAY_NAMES,
    AvailabilityConfigurationDTO,
    normalize_weekday_name,
    parse_hhmm_or_time,
    parse_iso_date,
    parse_iso_datetime,
)

_WEEKDAY_TO_INT: dict[str, int] = {name: idx for idx, name in enumerate(WEEKDAY_NAMES)}
_GOOGLE_SYNTHETIC_ROADMAP_ID: UUID = UUID(int=0)
_DEFAULT_HORIZON_DAYS: int = 365


@dataclass(frozen=True, slots=True)
class DominoShiftExecutionSummary:
    """Structured summary of a completed Domino Shift operation (UC-22)."""

    mode: DominoShiftMode
    affected_tasks_count: int
    affected_blocks_count: int
    available_days_shifted: int
    total_shifted_minutes: int
    projected_end_date: date | None
    deadline_exceeded: bool
    protected_blocks_shifted: tuple[UUID, ...]
    soft_overflow_applied: bool
    task_diffs: tuple[dict[str, Any], ...]
    deadline_overrun_days: int = 0
    remaining_minutes_after_target: int = 0


def _resolve_zone(tz_name: str | None) -> ZoneInfo:
    raw = (tz_name or "").strip() or "Asia/Ho_Chi_Minh"
    try:
        return ZoneInfo(raw)
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        return ZoneInfo("UTC")


def _build_default_availability(timezone: str) -> AvailabilityConfigurationDTO:
    return AvailabilityConfigurationDTO(
        mode="MODE_A",
        default_daily_quota_minutes=120,
        daily_quota_minutes=dict.fromkeys(WEEKDAY_NAMES, 120),
        availability_slots=(),
        disabled_weekdays=frozenset(),
        timezone=timezone,
    )


def _to_domino_availability(
    config: AvailabilityConfigurationDTO,
    *,
    daily_workload_cap_minutes: int | None = None,
) -> DominoAvailabilityInputDTO:
    mode_upper = (config.mode or "MODE_A").strip().upper()
    domino_mode: Literal["MODE_A", "MODE_B"] = (
        "MODE_B" if mode_upper in ("MODE_B", "FIXED_SLOTS", "SLOTS") else "MODE_A"
    )

    daily_quota_minutes: dict[int, int] = {}
    for raw_day, raw_mins in config.daily_quota_minutes.items():
        wname = normalize_weekday_name(raw_day)
        dow = _WEEKDAY_TO_INT.get(wname)
        if dow is not None:
            daily_quota_minutes[dow] = max(0, int(raw_mins))

    disabled_weekdays_set: set[int] = set()
    for raw_disabled in config.disabled_weekdays:
        wname = normalize_weekday_name(raw_disabled)
        dow = _WEEKDAY_TO_INT.get(wname)
        if dow is not None:
            disabled_weekdays_set.add(dow)

    slots_grouped: dict[int, list[DominoSlotWindowDTO]] = {}
    for slot in config.availability_slots:
        if not slot.is_active:
            continue
        wname = normalize_weekday_name(slot.day_of_week)
        dow = _WEEKDAY_TO_INT.get(wname)
        if dow is None:
            continue
        s_t = parse_hhmm_or_time(slot.start_time)
        raw_end_str = str(slot.end_time).strip()
        if raw_end_str == "24:00":
            e_min = 0
            end_offset = 1
        else:
            e_t = parse_hhmm_or_time(slot.end_time)
            if e_t is None:
                continue
            e_min = e_t.hour * 60 + e_t.minute
            end_offset = int(slot.end_day_offset or 0)
        if s_t is None:
            continue
        s_min = s_t.hour * 60 + s_t.minute
        slots_grouped.setdefault(dow, []).append(
            DominoSlotWindowDTO(
                start_minute=s_min,
                end_minute=e_min,
                end_day_offset=end_offset,
            )
        )

    slots_by_weekday: dict[int, tuple[DominoSlotWindowDTO, ...]] = {
        dow: tuple(windows) for dow, windows in slots_grouped.items()
    }

    return DominoAvailabilityInputDTO(
        mode=domino_mode,
        preferences=config.preferences,
        timezone=config.timezone or "Asia/Ho_Chi_Minh",
        default_daily_quota_minutes=max(0, int(config.default_daily_quota_minutes)),
        daily_quota_minutes=daily_quota_minutes,
        daily_workload_cap_minutes=(
            int(daily_workload_cap_minutes)
            if daily_workload_cap_minutes is not None and daily_workload_cap_minutes > 0
            else None
        ),
        disabled_weekdays=frozenset(disabled_weekdays_set),
        slots_by_weekday=slots_by_weekday,
    )


def _to_occupied_interval(
    *,
    sched_date: date | None,
    start_dt: datetime | None,
    end_dt: datetime | None,
    duration_minutes: int,
    source: str,
    tz: ZoneInfo,
) -> DominoOccupiedIntervalDTO | None:
    if start_dt is not None and end_dt is not None:
        aware_s = start_dt.replace(tzinfo=UTC) if start_dt.tzinfo is None else start_dt
        aware_e = end_dt.replace(tzinfo=UTC) if end_dt.tzinfo is None else end_dt
        local_s = aware_s.astimezone(tz)
        local_e = aware_e.astimezone(tz)
        if local_e <= local_s:
            local_e = local_e + timedelta(days=1)
        base_date = local_s.date()
        s_min = local_s.hour * 60 + local_s.minute
        e_min = (local_e.date() - base_date).days * 1440 + local_e.hour * 60 + local_e.minute
        if e_min <= s_min:
            return None
        dur = max(1, int(duration_minutes) if duration_minutes > 0 else (e_min - s_min))
        return DominoOccupiedIntervalDTO(
            block_date=base_date,
            start_minute=s_min,
            end_minute=e_min,
            duration_minutes=dur,
            source=source,
        )

    if sched_date is None:
        return None
    return DominoOccupiedIntervalDTO(
        block_date=sched_date,
        start_minute=None,
        end_minute=None,
        duration_minutes=max(0, int(duration_minutes)),
        source=source,
    )


def _build_occupied_intervals(
    effective_availability: EffectiveAvailabilityResultDTO,
    *,
    tz: ZoneInfo,
) -> tuple[DominoOccupiedIntervalDTO, ...]:
    occupied: list[DominoOccupiedIntervalDTO] = []
    has_gcal_blocked_records = any(
        isinstance(rec, dict) and rec.get("source") == "GOOGLE_CALENDAR_BUSY"
        for rec in effective_availability.blocked_intervals
    )

    # 1. Committed tasks/blocks from other active roadmaps (and synthetic GCal only if blocked_intervals lacks them)
    for ext in effective_availability.effective_existing_tasks:
        status = (
            str(ext.get("status", "TODO"))
            if isinstance(ext, dict)
            else str(getattr(ext, "status", "TODO"))
        ).upper()
        if status in ("CANCELLED", "COMPLETED"):
            continue

        ext_roadmap_id = (
            ext.get("roadmap_id") if isinstance(ext, dict) else getattr(ext, "roadmap_id", None)
        )
        ext_title = str(
            ext.get("title", "") if isinstance(ext, dict) else getattr(ext, "title", "")
        )
        is_synthetic_gcal = (
            ext_roadmap_id == _GOOGLE_SYNTHETIC_ROADMAP_ID and ext_title == "Google Calendar Busy"
        )
        if is_synthetic_gcal and has_gcal_blocked_records:
            continue

        ext_date = (
            parse_iso_date(ext.get("scheduled_date"))
            if isinstance(ext, dict)
            else parse_iso_date(getattr(ext, "scheduled_date", None))
        )
        ext_start = (
            parse_iso_datetime(ext.get("scheduled_start") or ext.get("planned_start_at"))
            if isinstance(ext, dict)
            else parse_iso_datetime(
                getattr(ext, "scheduled_start", None) or getattr(ext, "planned_start_at", None)
            )
        )
        ext_end = (
            parse_iso_datetime(ext.get("scheduled_end") or ext.get("planned_end_at"))
            if isinstance(ext, dict)
            else parse_iso_datetime(
                getattr(ext, "scheduled_end", None) or getattr(ext, "planned_end_at", None)
            )
        )
        ext_mins = (
            int(ext.get("estimated_minutes", 0) or 0)
            if isinstance(ext, dict)
            else int(getattr(ext, "estimated_minutes", 0) or 0)
        )

        dto = _to_occupied_interval(
            sched_date=ext_date,
            start_dt=ext_start,
            end_dt=ext_end,
            duration_minutes=ext_mins,
            source="GOOGLE_CALENDAR_BUSY" if is_synthetic_gcal else "OTHER_ROADMAP",
            tz=tz,
        )
        if dto is not None:
            occupied.append(dto)

    # 2. Google Calendar FreeBusy intervals from blocked_intervals
    for rec in effective_availability.blocked_intervals:
        if not isinstance(rec, dict) or rec.get("source") != "GOOGLE_CALENDAR_BUSY":
            continue
        b_date = parse_iso_date(rec.get("date"))
        b_start = parse_iso_datetime(rec.get("start_time"))
        b_end = parse_iso_datetime(rec.get("end_time"))
        b_mins = int(rec.get("duration_minutes", 0) or 0)
        dto = _to_occupied_interval(
            sched_date=b_date,
            start_dt=b_start,
            end_dt=b_end,
            duration_minutes=b_mins,
            source="GOOGLE_CALENDAR_BUSY",
            tz=tz,
        )
        if dto is not None:
            occupied.append(dto)

    return tuple(occupied)


def _build_tier2_proposal_data(
    *,
    result: DominoShiftResultDTO,
    tasks_by_id: dict[UUID, ExistingScheduledTaskDTO],
    dependencies: Sequence[ExistingTaskDependencyDTO],
) -> tuple[dict[str, Any], list[str]]:
    """Build UC-12 Tier-2 proposal_data strictly for the post-shift eligible items.

    Pre-pause overdue tasks/blocks (`< pause_start_date`) are intentionally excluded so
    unchanged historical overdue items never trigger false Tier-2 rejections.
    """
    shifted_task_ids = {tp.task_id for tp in result.shifted_tasks}
    task_dicts: list[dict[str, Any]] = []
    for tp in result.shifted_tasks:
        orig = tasks_by_id.get(tp.task_id)
        task_dicts.append(
            {
                "task_id": str(tp.task_id),
                "title": orig.title if orig is not None else f"Task {tp.task_id}",
                "estimated_minutes": tp.duration_minutes,
                "scheduled_date": tp.new_date.isoformat(),
                "scheduled_start": tp.new_start.isoformat() if tp.new_start is not None else None,
                "scheduled_end": tp.new_end.isoformat() if tp.new_end is not None else None,
            }
        )

    block_dicts: list[dict[str, Any]] = []
    scheduling_item_task_ids: list[str] = []

    if result.shifted_blocks:
        block_task_ids = {bp.task_id for bp in result.shifted_blocks}
        for bp in result.shifted_blocks:
            orig = tasks_by_id.get(bp.task_id)
            block_dicts.append(
                {
                    "task_id": str(bp.task_id),
                    "title": orig.title if orig is not None else f"Task {bp.task_id}",
                    "block_date": bp.new_date.isoformat(),
                    "scheduled_start": (
                        bp.new_start.isoformat() if bp.new_start is not None else None
                    ),
                    "scheduled_end": bp.new_end.isoformat() if bp.new_end is not None else None,
                    "scheduled_duration_minutes": bp.duration_minutes,
                }
            )
            scheduling_item_task_ids.append(str(bp.task_id))

        # Include any eligible blockless tasks alongside blocks so they are also validated
        for tp in result.shifted_tasks:
            if tp.task_id in block_task_ids:
                continue
            orig = tasks_by_id.get(tp.task_id)
            block_dicts.append(
                {
                    "task_id": str(tp.task_id),
                    "title": orig.title if orig is not None else f"Task {tp.task_id}",
                    "block_date": tp.new_date.isoformat(),
                    "scheduled_start": (
                        tp.new_start.isoformat() if tp.new_start is not None else None
                    ),
                    "scheduled_end": tp.new_end.isoformat() if tp.new_end is not None else None,
                    "scheduled_duration_minutes": tp.duration_minutes,
                }
            )
            scheduling_item_task_ids.append(str(tp.task_id))
    else:
        scheduling_item_task_ids = [str(tp.task_id) for tp in result.shifted_tasks]

    dep_dicts = [
        {
            "predecessor_id": str(dep.predecessor_id),
            "successor_id": str(dep.successor_id),
            "is_mandatory": bool(dep.is_mandatory),
        }
        for dep in dependencies
        if dep.predecessor_id in shifted_task_ids and dep.successor_id in shifted_task_ids
    ]

    return (
        {
            "tasks": task_dicts,
            "schedule_blocks": block_dicts,
            "dependencies": dep_dicts,
        },
        scheduling_item_task_ids,
    )


class DominoShiftOrchestrator:
    """Reusable application service executing Domino Shift + UC-12 Tier-2 Gate + Persistence."""

    def __init__(
        self,
        *,
        execution_sync_port: ExecutionScheduleSyncPort | None = None,
        block_repo: ScheduleBlockRepositoryPort | None = None,
        availability_query_port: AvailabilityQueryPort | None = None,
        calendar_connection_query_port: CalendarConnectionQueryPort | None = None,
        domino_engine: DominoShiftEnginePort | None = None,
    ) -> None:
        self._execution_sync_port = execution_sync_port
        self._block_repo = block_repo
        self._availability_port = availability_query_port
        self._calendar_connection_port = calendar_connection_query_port
        self._domino_engine = domino_engine or create_domino_shift_engine()

    async def _is_external_calendar_connected(self, user_id: UUID) -> bool:
        if self._calendar_connection_port is None:
            return False
        for provider in ("GOOGLE", "OUTLOOK"):
            try:
                snap = await self._calendar_connection_port.get_connection_snapshot(
                    user_id=user_id,
                    provider=provider,
                )
                if snap is not None and snap.is_active:
                    return True
            except Exception:
                continue
        return False

    async def execute(
        self,
        *,
        user_id: UUID,
        roadmap: Roadmap,
        schedule: OfficialSchedule | None,
        other_active_roadmaps: Sequence[Roadmap],
        mode: DominoShiftMode,
        pause_start_date: date,
        pause_end_date: date,
        current_local_date: date,
        user_timezone: str,
        confirm_soft_overflow: bool,
        effective_now: datetime,
        horizon_days: int = _DEFAULT_HORIZON_DAYS,
    ) -> DominoShiftExecutionSummary:
        if self._execution_sync_port is None and self._block_repo is None:
            return DominoShiftExecutionSummary(
                mode=mode,
                affected_tasks_count=0,
                affected_blocks_count=0,
                available_days_shifted=0,
                total_shifted_minutes=0,
                projected_end_date=None,
                deadline_exceeded=False,
                protected_blocks_shifted=(),
                soft_overflow_applied=False,
                task_diffs=(),
            )

        # 1. Load target roadmap tasks, dependencies, and lock schedule blocks
        tasks: list[ExistingScheduledTaskDTO] = []
        dependencies: list[ExistingTaskDependencyDTO] = []
        if self._execution_sync_port is not None:
            tasks = await self._execution_sync_port.get_tasks_for_roadmaps(
                [roadmap.id],
                roadmap_target_dates={roadmap.id: roadmap.target_date},
            )
            if hasattr(self._execution_sync_port, "get_task_dependencies_for_roadmap"):
                dependencies = await self._execution_sync_port.get_task_dependencies_for_roadmap(
                    roadmap.id
                )

        all_blocks: list[ScheduleBlock] = []
        if self._block_repo is not None:
            all_blocks = await call_for_update(self._block_repo.list_by_roadmap_ids, [roadmap.id])

        # 2. Load other active roadmaps' occupancy
        other_ids = [r.id for r in other_active_roadmaps if r.id != roadmap.id]
        other_tasks: list[ExistingScheduledTaskDTO] = []
        if other_ids and self._execution_sync_port is not None:
            other_target_dates = {
                r.id: r.target_date for r in other_active_roadmaps if r.id != roadmap.id
            }
            other_tasks = await self._execution_sync_port.get_tasks_for_roadmaps(
                other_ids,
                roadmap_target_dates=other_target_dates,
            )
            if self._block_repo is not None:
                other_blocks = await self._block_repo.list_by_roadmap_ids(other_ids)
                other_tasks = expand_existing_schedule_occupancy(other_tasks, other_blocks)

        # 3. Resolve effective availability (Manual Hybrid vs Google Calendar FreeBusy)
        anchor_date = pause_end_date + timedelta(days=1) if mode == "PAUSE" else current_local_date
        horizon_end = anchor_date + timedelta(days=max(1, int(horizon_days)))

        if self._availability_port is not None or self._calendar_connection_port is not None:
            effective_avail_uc = GetEffectiveAvailabilityUseCase(
                availability_query_port=self._availability_port,
                calendar_connection_query_port=self._calendar_connection_port,
                execution_sync_port=self._execution_sync_port,
            )
            effective_availability = await effective_avail_uc.execute(
                user_id=user_id,
                start_date=anchor_date,
                target_date=horizon_end,
                timezone=user_timezone,
                existing_tasks=other_tasks,
                exclude_roadmap_id=roadmap.id,
            )
        else:
            effective_availability = EffectiveAvailabilityResultDTO(
                availability_config=_build_default_availability(user_timezone),
                blocked_intervals=(),
                source_metadata={"source_type": "DEFAULT_FALLBACK"},
                warnings=(),
                effective_existing_tasks=tuple(other_tasks),
            )

        # 4. Check active external calendar connection so PENDING_SYNC is only set when connected (M2)
        external_calendar_connected = await self._is_external_calendar_connected(user_id)

        # 5. Build DominoShiftRequestDTO & run pure DominoShiftEngine
        tz = _resolve_zone(effective_availability.availability_config.timezone or user_timezone)
        domino_availability = _to_domino_availability(
            effective_availability.availability_config,
            daily_workload_cap_minutes=(
                schedule.daily_workload_cap_minutes if schedule is not None else None
            ),
        )
        occupied_intervals = _build_occupied_intervals(effective_availability, tz=tz)

        domino_tasks = tuple(
            DominoTaskInputDTO(
                task_id=t.task_id,
                title=t.title,
                status=t.status,
                scheduled_date=t.scheduled_date,
                scheduled_start=t.scheduled_start,
                scheduled_end=t.scheduled_end,
                estimated_minutes=t.estimated_minutes,
            )
            for t in tasks
        )
        domino_blocks = tuple(
            DominoBlockInputDTO(
                block_id=b.id,
                task_id=b.task_id if b.task_id is not None else b.id,
                sequence_in_task=b.sequence_in_task,
                block_date=b.block_date,
                start_time=b.start_time,
                end_time=b.end_time,
                scheduled_duration_minutes=b.scheduled_duration_minutes,
                is_protected=b.is_protected,
                status=b.status,
                block_type=b.block_type,
            )
            for b in all_blocks
        )
        domino_deps = tuple(
            DominoDependencyInputDTO(
                predecessor_id=d.predecessor_id,
                successor_id=d.successor_id,
                is_mandatory=d.is_mandatory,
            )
            for d in dependencies
        )

        local_now = effective_now.astimezone(tz)
        current_local_minute = (
            local_now.hour * 60 + local_now.minute
            if local_now.date() == current_local_date
            else None
        )

        request = DominoShiftRequestDTO(
            mode=mode,
            pause_start_date=pause_start_date,
            pause_end_date=pause_end_date,
            current_local_date=current_local_date,
            target_date=roadmap.target_date,
            tasks=domino_tasks,
            blocks=domino_blocks,
            dependencies=domino_deps,
            availability=domino_availability,
            occupied_intervals=occupied_intervals,
            horizon_days=horizon_days,
            current_local_minute=current_local_minute,
        )
        result = self._domino_engine.compute_shift(request)

        # 6. Reject hard violations from DominoShiftEngine
        if result.status == "INVALID":
            raise ProposalValidationGateError(
                message="Không thể dời lịch sang khung giờ mới do xung đột với thời gian rảnh hoặc thứ tự bài học.",
                code="PROPOSAL_VALIDATION_FAILED",
                violations=[v.to_dict() for v in result.violations],
            )

        # 7. Defense-in-depth UC-12 Tier-2 Deterministic Validation Gate
        tasks_by_id = {t.task_id: t for t in tasks}
        merged_soft_warnings: list[dict[str, Any]] = [
            w.to_dict() for w in result.soft_overflow_warnings
        ]
        seen_warning_keys: set[tuple[str, str]] = {
            (str(w.task_id), w.scheduled_date.isoformat()) for w in result.soft_overflow_warnings
        }

        if result.shifted_blocks or result.shifted_tasks:
            proposal_data, scheduling_item_task_ids = _build_tier2_proposal_data(
                result=result,
                tasks_by_id=tasks_by_id,
                dependencies=dependencies,
            )
            tier2_violations, tier2_soft_warnings = run_tier2_gate(
                proposal_data,
                availability=effective_availability.availability_config,
                existing_tasks=effective_availability.effective_existing_tasks,
                current_roadmap_target_date=None,
                allow_unscheduled_tasks=True,
            )
            if tier2_violations:
                raise ProposalValidationGateError(
                    message="Không thể dời lịch sang khung giờ mới vì lịch học sau điều chỉnh còn xung đột với lịch rảnh hoặc thứ tự bài học.",
                    code="PROPOSAL_VALIDATION_FAILED",
                    violations=[v.to_dict() for v in tier2_violations],
                )
            for tw in tier2_soft_warnings:
                resolved_tid = (
                    scheduling_item_task_ids[tw.task_index]
                    if 0 <= tw.task_index < len(scheduling_item_task_ids)
                    else str(tw.task_index)
                )
                dedup_key = (resolved_tid, tw.scheduled_date.isoformat())
                if dedup_key in seen_warning_keys:
                    continue
                seen_warning_keys.add(dedup_key)
                warning_dict = tw.to_dict()
                if 0 <= tw.task_index < len(scheduling_item_task_ids):
                    orig_task = tasks_by_id.get(UUID(resolved_tid))
                    if orig_task is not None:
                        warning_dict["task_title"] = orig_task.title
                    warning_dict["task_id"] = resolved_tid
                merged_soft_warnings.append(warning_dict)

        if merged_soft_warnings and not confirm_soft_overflow:
            total_overflow = sum(int(w.get("overflow_minutes", 0)) for w in merged_soft_warnings)
            raise SoftOverflowConfirmationRequiredError(
                overflow_minutes=total_overflow,
                warnings=merged_soft_warnings,
            )

        # 8. Persist mutated ScheduleBlocks & Tasks atomically inside caller's AsyncUnitOfWork
        block_by_id = {b.id: b for b in all_blocks}
        mutated_blocks: list[ScheduleBlock] = []
        for bp in result.shifted_blocks:
            if not bp.changed:
                continue
            blk = block_by_id.get(bp.block_id)
            if blk is None:
                continue
            blk.block_date = bp.new_date
            if bp.new_start is not None:
                blk.start_time = bp.new_start
            if bp.new_end is not None:
                blk.end_time = bp.new_end
            blk.updated_at = effective_now
            if external_calendar_connected:
                blk.sync_status = "PENDING_SYNC"
            mutated_blocks.append(blk)

        if mutated_blocks and self._block_repo is not None:
            await self._block_repo.save_all(mutated_blocks)

        task_updates: list[DominoTaskScheduleUpdateDTO] = []
        task_diffs: list[dict[str, Any]] = []
        for tp in result.shifted_tasks:
            if not tp.changed:
                continue
            task_updates.append(
                DominoTaskScheduleUpdateDTO(
                    task_id=tp.task_id,
                    scheduled_date=tp.new_date,
                    scheduled_start=tp.new_start,
                    scheduled_end=tp.new_end,
                )
            )
            task_diffs.append(
                {
                    "task_id": str(tp.task_id),
                    "old_date": tp.old_date.isoformat() if tp.old_date is not None else None,
                    "new_date": tp.new_date.isoformat(),
                    "old_start": tp.old_start.isoformat() if tp.old_start is not None else None,
                    "new_start": tp.new_start.isoformat() if tp.new_start is not None else None,
                    "old_end": tp.old_end.isoformat() if tp.old_end is not None else None,
                    "new_end": tp.new_end.isoformat() if tp.new_end is not None else None,
                    "duration_minutes": tp.duration_minutes,
                }
            )

        affected_tasks_count = len(task_updates)
        if task_updates and self._execution_sync_port is not None:
            affected_tasks_count = (
                await self._execution_sync_port.apply_domino_task_schedule_updates(
                    roadmap_id=roadmap.id,
                    updates=task_updates,
                    now=effective_now,
                )
            )

        return DominoShiftExecutionSummary(
            mode=mode,
            affected_tasks_count=affected_tasks_count,
            affected_blocks_count=len(mutated_blocks),
            available_days_shifted=result.available_days_shifted,
            total_shifted_minutes=result.total_shifted_minutes,
            projected_end_date=result.projected_end_date,
            deadline_exceeded=result.deadline_exceeded,
            protected_blocks_shifted=result.protected_blocks_shifted,
            soft_overflow_applied=bool(merged_soft_warnings) and confirm_soft_overflow,
            task_diffs=tuple(task_diffs),
            deadline_overrun_days=result.deadline_overrun_days,
            remaining_minutes_after_target=result.remaining_minutes_after_target,
        )


# Public aliases reused by other deterministic placement services (e.g. revision scheduling).
to_domino_availability = _to_domino_availability
build_occupied_intervals = _build_occupied_intervals
