from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from src.account.public_api import (
    AvailabilityQueryPort,
    CalendarConnectionQueryPort,
    UserQueryPort,
)
from src.evaluation.public_api import (
    DominoShiftEnginePort,
    DominoShiftMode,
    PauseRecordPort,
    ScheduleChangeLogPort,
)
from src.execution.public_api import ExecutionScheduleSyncPort
from src.planning.application.dtos.planning_dtos import RoadmapDetailDTO
from src.planning.application.ports.planning_repository_ports import (
    GoalRepositoryPort,
    MilestoneRepositoryPort,
    OfficialScheduleRepositoryPort,
    RoadmapRepositoryPort,
    ScheduleProposalRepositoryPort,
)
from src.planning.application.ports.schedule_block_repository_port import (
    ScheduleBlockRepositoryPort,
)
from src.planning.application.ports.schedule_change_history_port import (
    ActivePauseItemDTO,
    ScheduleChangeHistoryDTO,
    ScheduleChangeHistoryQueryPort,
    ScheduleChangeLogItemDTO,
)
from src.planning.application.services.domino_shift_orchestrator import (
    DominoShiftExecutionSummary,
    DominoShiftOrchestrator,
)
from src.planning.application.services.preliminary_feasibility_service import (
    refresh_roadmap_preliminary_feasibility,
)
from src.planning.application.services.repo_lock import call_for_update
from src.planning.domain.exceptions.planning_exceptions import (
    ActiveStudySessionBlocksPauseError,
    InvalidRoadmapStateTransitionError,
    PlanningDomainError,
    RoadmapNotFoundError,
)
from src.planning.domain.models.roadmap import Roadmap, RoadmapStatus
from src.shared_kernel.application.uow import AsyncUnitOfWork


@dataclass(frozen=True, slots=True)
class PauseResumeRoadmapResult:
    """Result pairing the persisted Roadmap with its Domino Shift summary (UC-22)."""

    roadmap: Roadmap
    summary: DominoShiftExecutionSummary


def _resolve_learner_local_date(now: datetime, timezone_name: str | None) -> date:
    ref_now = now if now.tzinfo is not None else now.replace(tzinfo=UTC)
    raw_tz = (timezone_name or "").strip() or "Asia/Ho_Chi_Minh"
    try:
        tz = ZoneInfo(raw_tz)
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        tz = ZoneInfo("UTC")
    return ref_now.astimezone(tz).date()


class ListRoadmapsUseCase:
    """List roadmaps belonging to a learner with optional status filter (UC-10)."""

    def __init__(self, *, roadmap_repo: RoadmapRepositoryPort) -> None:
        self._roadmap_repo = roadmap_repo

    async def execute(
        self,
        *,
        user_id: UUID,
        status: str | None = None,
    ) -> list[Roadmap]:
        return await self._roadmap_repo.list_by_user_id(user_id, status=status)


class GetRoadmapDetailUseCase:
    """Retrieve full Roadmap details including Goal, Milestones, OfficialSchedule, Tasks & Draft Proposal (UC-10)."""

    def __init__(
        self,
        *,
        goal_repo: GoalRepositoryPort,
        roadmap_repo: RoadmapRepositoryPort,
        milestone_repo: MilestoneRepositoryPort,
        schedule_repo: OfficialScheduleRepositoryPort,
        proposal_repo: ScheduleProposalRepositoryPort,
        execution_sync_port: ExecutionScheduleSyncPort | None = None,
    ) -> None:
        self._goal_repo = goal_repo
        self._roadmap_repo = roadmap_repo
        self._milestone_repo = milestone_repo
        self._schedule_repo = schedule_repo
        self._proposal_repo = proposal_repo
        self._execution_sync_port = execution_sync_port

    async def execute(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID,
    ) -> RoadmapDetailDTO:
        roadmap = await self._roadmap_repo.get_by_id_for_user(roadmap_id, user_id)
        if roadmap is None:
            raise RoadmapNotFoundError()

        goal = await self._goal_repo.get_by_id(roadmap.goal_id)
        milestones = await self._milestone_repo.list_by_roadmap_id(roadmap_id)
        official_schedule = await self._schedule_repo.get_by_roadmap_id(roadmap_id)
        current_draft = await self._proposal_repo.get_current_draft(roadmap_id)
        scheduled_tasks = (
            await self._execution_sync_port.get_tasks_for_roadmaps(
                [roadmap_id],
                roadmap_target_dates={roadmap_id: roadmap.target_date},
            )
            if self._execution_sync_port is not None
            else []
        )

        return RoadmapDetailDTO(
            roadmap=roadmap,
            goal=goal,
            milestones=milestones,
            official_schedule=official_schedule,
            current_draft_proposal=current_draft,
            scheduled_tasks=scheduled_tasks,
        )


class UpdateRoadmapUseCase:
    """Update metadata or status of a learner's Roadmap enforcing state transitions & OS-02 (UC-10)."""

    def __init__(
        self,
        *,
        goal_repo: GoalRepositoryPort,
        roadmap_repo: RoadmapRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query_port: UserQueryPort | None = None,
        milestone_repo: MilestoneRepositoryPort | None = None,
        proposal_repo: ScheduleProposalRepositoryPort | None = None,
        availability_query_port: AvailabilityQueryPort | None = None,
        execution_sync_port: ExecutionScheduleSyncPort | None = None,
        block_repo: ScheduleBlockRepositoryPort | None = None,
        calendar_connection_query_port: CalendarConnectionQueryPort | None = None,
    ) -> None:
        self._goal_repo = goal_repo
        self._roadmap_repo = roadmap_repo
        self._uow = uow
        self._user_query_port = user_query_port
        self._milestone_repo = milestone_repo
        self._proposal_repo = proposal_repo
        self._availability_port = availability_query_port
        self._execution_sync_port = execution_sync_port
        self._block_repo = block_repo
        self._calendar_connection_port = calendar_connection_query_port

    async def execute(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID,
        title: str | None = None,
        description: str | None = None,
        start_date: date | None = None,
        target_date: date | None = None,
        status: str | None = None,
        tier: str | None = None,
        now: datetime | None = None,
    ) -> Roadmap:
        effective_now = now or datetime.now(UTC)
        roadmap = await self._roadmap_repo.get_by_id_for_user(roadmap_id, user_id)
        if roadmap is None:
            raise RoadmapNotFoundError()

        if roadmap.status in (RoadmapStatus.ARCHIVED, RoadmapStatus.COMPLETED):
            raise InvalidRoadmapStateTransitionError(
                current_status=roadmap.status.value,
                target_status=status or roadmap.status.value,
                message="Không thể chỉnh sửa lộ trình đã hoàn thành hoặc lưu trữ.",
            )

        prev_title = roadmap.title
        prev_start = roadmap.start_date
        prev_target = roadmap.target_date

        if title is not None and title.strip():
            roadmap.title = title.strip()
        if description is not None:
            roadmap.description = description
        if start_date is not None:
            roadmap.start_date = start_date
        if target_date is not None:
            roadmap.target_date = target_date

        # Re-validate date range invariant
        roadmap.__post_init__()
        roadmap.updated_at = effective_now

        dates_or_title_changed = (
            roadmap.title != prev_title
            or roadmap.start_date != prev_start
            or roadmap.target_date != prev_target
        )

        if status is not None:
            target_status = RoadmapStatus(status.strip().upper())
            if target_status != roadmap.status:
                if target_status == RoadmapStatus.ACTIVE:
                    effective_max_roadmaps: int | None = None
                    effective_tier = tier or "FREE"
                    if tier is None and self._user_query_port is not None:
                        snap = await self._user_query_port.get_user_by_id(user_id)
                        if snap is not None:
                            effective_tier = snap.tier
                            effective_max_roadmaps = snap.max_active_roadmaps
                    active_count = await self._roadmap_repo.count_active_by_user_id(
                        user_id,
                        exclude_roadmap_id=roadmap_id,
                    )
                    roadmap.activate(
                        effective_now,
                        tier=effective_tier,
                        max_active_roadmaps=effective_max_roadmaps,
                        current_active_count=active_count,
                    )
                elif target_status == RoadmapStatus.PAUSED:
                    roadmap.pause(effective_now)
                elif target_status == RoadmapStatus.COMPLETED:
                    roadmap.complete(effective_now)
                elif target_status == RoadmapStatus.ARCHIVED:
                    roadmap.archive(effective_now)

        goal = await self._goal_repo.get_by_id(roadmap.goal_id)
        if goal is not None and (target_date is not None or (title is not None and title.strip())):
            if title is not None and title.strip():
                goal.title = title.strip()
            if target_date is not None:
                goal.target_date = target_date
            goal.updated_at = effective_now

        milestones = (
            await self._milestone_repo.list_by_roadmap_id(roadmap_id)
            if (dates_or_title_changed and self._milestone_repo is not None)
            else []
        )
        refresh_res = None
        if dates_or_title_changed and milestones:
            refresh_res = await refresh_roadmap_preliminary_feasibility(
                user_id=user_id,
                roadmap=roadmap,
                milestones=milestones,
                goal=goal,
                goal_repo=self._goal_repo,
                roadmap_repo=self._roadmap_repo,
                proposal_repo=None,
                availability_query_port=self._availability_port,
                execution_sync_port=self._execution_sync_port,
                block_repo=self._block_repo,
                user_query_port=self._user_query_port,
                calendar_connection_query_port=self._calendar_connection_port,
                force_recompute=(roadmap.start_date != prev_start),
                discard_drafts_on_change=False,
                now=effective_now,
            )

        async with self._uow:
            saved_roadmap = await self._roadmap_repo.save(roadmap)
            if goal is not None and (
                target_date is not None or (title is not None and title.strip())
            ):
                await self._goal_repo.save(goal)
            if (
                refresh_res is not None
                and refresh_res.milestones_dirty
                and self._milestone_repo is not None
            ):
                await self._milestone_repo.save_many(roadmap_id, milestones)
            if self._proposal_repo is not None and (
                dates_or_title_changed or (refresh_res is not None and refresh_res.drifted)
            ):
                await self._proposal_repo.discard_existing_drafts(roadmap_id, effective_now)
            await self._uow.commit()

        return saved_roadmap


class ArchiveRoadmapUseCase:
    """Archive a Roadmap (INITIALIZED | ACTIVE | PAUSED -> ARCHIVED) (UC-10)."""

    def __init__(
        self,
        *,
        goal_repo: GoalRepositoryPort,
        roadmap_repo: RoadmapRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._goal_repo = goal_repo
        self._roadmap_repo = roadmap_repo
        self._uow = uow

    async def execute(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID,
        now: datetime | None = None,
    ) -> Roadmap:
        effective_now = now or datetime.now(UTC)
        roadmap = await self._roadmap_repo.get_by_id_for_user(roadmap_id, user_id)
        if roadmap is None:
            raise RoadmapNotFoundError()

        roadmap.archive(effective_now)

        async with self._uow:
            saved_roadmap = await self._roadmap_repo.save(roadmap)
            goal = await self._goal_repo.get_by_id(roadmap.goal_id)
            if goal is not None:
                goal.archive(effective_now)
                await self._goal_repo.save(goal)
            await self._uow.commit()

        return saved_roadmap


class PauseRoadmapUseCase:
    """Pause an ACTIVE Roadmap (`ACTIVE -> PAUSED`), run Domino Shift, and log event (`UC-22`, `BUSR-07`)."""

    DEFAULT_PAUSE_REASON = "Tạm dừng lộ trình học tập theo yêu cầu của bạn"

    def __init__(
        self,
        *,
        roadmap_repo: RoadmapRepositoryPort,
        schedule_repo: OfficialScheduleRepositoryPort,
        uow: AsyncUnitOfWork,
        schedule_change_log_port: ScheduleChangeLogPort | None = None,
        pause_record_port: PauseRecordPort | None = None,
        user_query_port: UserQueryPort | None = None,
        execution_sync_port: ExecutionScheduleSyncPort | None = None,
        block_repo: ScheduleBlockRepositoryPort | None = None,
        availability_query_port: AvailabilityQueryPort | None = None,
        calendar_connection_query_port: CalendarConnectionQueryPort | None = None,
        domino_shift_engine: DominoShiftEnginePort | None = None,
    ) -> None:
        self._roadmap_repo = roadmap_repo
        self._schedule_repo = schedule_repo
        self._uow = uow
        self._change_log_port = schedule_change_log_port
        self._pause_record_port = pause_record_port
        self._user_query_port = user_query_port
        self._execution_sync_port = execution_sync_port
        self._orchestrator = DominoShiftOrchestrator(
            execution_sync_port=execution_sync_port,
            block_repo=block_repo,
            availability_query_port=availability_query_port,
            calendar_connection_query_port=calendar_connection_query_port,
            domino_engine=domino_shift_engine,
        )

    async def execute_with_summary(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID,
        pause_start_date: date | None = None,
        pause_end_date: date | None = None,
        reason: str | None = None,
        confirm_soft_overflow: bool = False,
        now: datetime | None = None,
    ) -> PauseResumeRoadmapResult:
        effective_now = now or datetime.now(UTC)

        user_timezone = "UTC"
        if self._user_query_port is not None:
            user_snap = await self._user_query_port.get_user_by_id(user_id)
            if user_snap is not None and user_snap.timezone:
                user_timezone = user_snap.timezone
            else:
                user_timezone = "Asia/Ho_Chi_Minh"

        learner_local_today = _resolve_learner_local_date(effective_now, user_timezone)
        effective_start_date = (
            pause_start_date if pause_start_date is not None else learner_local_today
        )
        effective_end_date = pause_end_date if pause_end_date is not None else effective_start_date

        if effective_start_date < learner_local_today:
            raise PlanningDomainError(
                message=(
                    "Ngày bắt đầu tạm dừng không được nhỏ hơn ngày hiện tại theo múi giờ của bạn."
                ),
                code="INVALID_PAUSE_DATE_RANGE",
            )
        if effective_end_date < effective_start_date:
            raise PlanningDomainError(
                message=("Ngày kết thúc tạm dừng phải lớn hơn hoặc bằng ngày bắt đầu tạm dừng."),
                code="INVALID_PAUSE_DATE_RANGE",
            )

        effective_reason = (reason or "").strip() or self.DEFAULT_PAUSE_REASON

        async with self._uow:
            locked_roadmaps = await call_for_update(self._roadmap_repo.list_by_user_id, user_id)
            roadmap = next((r for r in locked_roadmaps if r.id == roadmap_id), None)
            if roadmap is None:
                roadmap = await call_for_update(
                    self._roadmap_repo.get_by_id_for_user, roadmap_id, user_id
                )
            if roadmap is None:
                raise RoadmapNotFoundError()

            if roadmap.status != RoadmapStatus.ACTIVE:
                raise InvalidRoadmapStateTransitionError(
                    current_status=roadmap.status.value,
                    target_status=RoadmapStatus.PAUSED.value,
                )

            if (
                self._execution_sync_port is not None
                and hasattr(self._execution_sync_port, "has_active_study_session")
                and await self._execution_sync_port.has_active_study_session(
                    user_id=user_id,
                    roadmap_id=roadmap_id,
                )
            ):
                raise ActiveStudySessionBlocksPauseError()

            other_active = [
                r
                for r in locked_roadmaps
                if r.id != roadmap_id and r.status == RoadmapStatus.ACTIVE
            ]
            schedule = await call_for_update(self._schedule_repo.get_by_roadmap_id, roadmap_id)

            summary = await self._orchestrator.execute(
                user_id=user_id,
                roadmap=roadmap,
                schedule=schedule,
                other_active_roadmaps=other_active,
                mode="PAUSE",
                pause_start_date=effective_start_date,
                pause_end_date=effective_end_date,
                current_local_date=learner_local_today,
                user_timezone=user_timezone,
                confirm_soft_overflow=confirm_soft_overflow,
                effective_now=effective_now,
            )

            # BUSR-07 & Decision #2: never increment reschedule_count / weekly_reschedule_used
            # and never mutate roadmap.target_date or goal.target_date
            roadmap.pause(effective_now)
            saved_roadmap = await self._roadmap_repo.save(roadmap)

            if self._pause_record_port is not None:
                await self._pause_record_port.create_active_pause(
                    roadmap_id=roadmap_id,
                    pause_start_date=effective_start_date,
                    pause_end_date=pause_end_date,
                    reason=effective_reason,
                    now=effective_now,
                )

            if self._change_log_port is not None:
                await self._change_log_port.log_schedule_change(
                    roadmap_id=roadmap_id,
                    schedule_id=schedule.id if schedule is not None else None,
                    trigger_type="DOMINO_SHIFT",
                    reason=effective_reason,
                    affected_tasks_count=summary.affected_tasks_count,
                    total_shifted_minutes=summary.total_shifted_minutes,
                    counts_toward_budget=False,
                    disruption_category="LEGITIMATE_EXTERNAL_CALENDAR",
                    diff_payload={
                        "action": "ROADMAP_PAUSED",
                        "mode": summary.mode,
                        "paused_at": effective_now.isoformat(),
                        "pause_start_date": effective_start_date.isoformat(),
                        "pause_end_date": (
                            pause_end_date.isoformat() if pause_end_date is not None else None
                        ),
                        "planned_pause_end_date": effective_end_date.isoformat(),
                        "reason": effective_reason,
                        "affected_blocks_count": summary.affected_blocks_count,
                        "available_days_shifted": summary.available_days_shifted,
                        "projected_end_date": (
                            summary.projected_end_date.isoformat()
                            if summary.projected_end_date is not None
                            else None
                        ),
                        "deadline_exceeded": summary.deadline_exceeded,
                        "deadline_overrun_days": summary.deadline_overrun_days,
                        "remaining_minutes_after_target": summary.remaining_minutes_after_target,
                        "protected_blocks_shifted": [
                            str(bid) for bid in summary.protected_blocks_shifted
                        ],
                        "soft_overflow_applied": summary.soft_overflow_applied,
                        "task_diffs": list(summary.task_diffs),
                        "counts_toward_budget": False,
                    },
                    now=effective_now,
                )
            await self._uow.commit()

        return PauseResumeRoadmapResult(roadmap=saved_roadmap, summary=summary)

    async def execute(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID,
        pause_start_date: date | None = None,
        pause_end_date: date | None = None,
        reason: str | None = None,
        confirm_soft_overflow: bool = False,
        now: datetime | None = None,
    ) -> Roadmap:
        result = await self.execute_with_summary(
            user_id=user_id,
            roadmap_id=roadmap_id,
            pause_start_date=pause_start_date,
            pause_end_date=pause_end_date,
            reason=reason,
            confirm_soft_overflow=confirm_soft_overflow,
            now=now,
        )
        return result.roadmap


class ListScheduleChangesUseCase:
    """List schedule change history and active pause records strictly scoped to learner's roadmaps."""

    def __init__(
        self,
        *,
        roadmap_repo: RoadmapRepositoryPort,
        history_query_port: ScheduleChangeHistoryQueryPort,
    ) -> None:
        self._roadmap_repo = roadmap_repo
        self._history_query_port = history_query_port

    async def execute(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID | None = None,
        limit: int = 30,
    ) -> ScheduleChangeHistoryDTO:
        effective_limit = max(1, min(100, int(limit)))

        if roadmap_id is not None:
            roadmap = await self._roadmap_repo.get_by_id_for_user(roadmap_id, user_id)
            if roadmap is None:
                raise RoadmapNotFoundError()
            roadmap_titles: dict[UUID, str] = {roadmap.id: roadmap.title}
        else:
            roadmaps = await self._roadmap_repo.list_by_user_id(user_id)
            if not roadmaps:
                return ScheduleChangeHistoryDTO(items=[], active_pauses=[])
            roadmap_titles = {r.id: r.title for r in roadmaps}

        roadmap_ids = list(roadmap_titles.keys())
        raw_items = await self._history_query_port.list_schedule_change_logs(
            roadmap_ids,
            limit=effective_limit,
        )
        raw_pauses = await self._history_query_port.list_active_pauses(roadmap_ids)

        enriched_items = [
            ScheduleChangeLogItemDTO(
                id=item.id,
                roadmap_id=item.roadmap_id,
                roadmap_title=item.roadmap_title or roadmap_titles.get(item.roadmap_id, ""),
                schedule_id=item.schedule_id,
                task_id=item.task_id,
                trigger_type=item.trigger_type,
                action_type=item.action_type,
                reason=item.reason,
                affected_tasks_count=item.affected_tasks_count,
                total_shifted_minutes=item.total_shifted_minutes,
                diff_payload=dict(item.diff_payload),
                disruption_category=item.disruption_category,
                counts_toward_budget=item.counts_toward_budget,
                created_at=item.created_at,
            )
            for item in raw_items
        ]
        enriched_pauses = [
            ActivePauseItemDTO(
                id=pause.id,
                roadmap_id=pause.roadmap_id,
                roadmap_title=pause.roadmap_title or roadmap_titles.get(pause.roadmap_id, ""),
                pause_start_date=pause.pause_start_date,
                pause_end_date=pause.pause_end_date,
                shifted_days=pause.shifted_days,
                reason=pause.reason,
                status=pause.status,
                created_at=pause.created_at,
                updated_at=pause.updated_at,
            )
            for pause in raw_pauses
        ]

        return ScheduleChangeHistoryDTO(
            items=enriched_items,
            active_pauses=enriched_pauses,
        )


class ResumeRoadmapUseCase:
    """Resume a PAUSED Roadmap (`PAUSED -> ACTIVE`) applying Domino Shift without increasing `reschedule_count` (`UC-22`)."""

    def __init__(
        self,
        *,
        goal_repo: GoalRepositoryPort,
        roadmap_repo: RoadmapRepositoryPort,
        schedule_repo: OfficialScheduleRepositoryPort,
        uow: AsyncUnitOfWork,
        execution_sync_port: ExecutionScheduleSyncPort | None = None,
        block_repo: ScheduleBlockRepositoryPort | None = None,
        user_query_port: UserQueryPort | None = None,
        schedule_change_log_port: ScheduleChangeLogPort | None = None,
        pause_record_port: PauseRecordPort | None = None,
        availability_query_port: AvailabilityQueryPort | None = None,
        calendar_connection_query_port: CalendarConnectionQueryPort | None = None,
        domino_shift_engine: DominoShiftEnginePort | None = None,
    ) -> None:
        self._goal_repo = goal_repo
        self._roadmap_repo = roadmap_repo
        self._schedule_repo = schedule_repo
        self._uow = uow
        self._execution_sync_port = execution_sync_port
        self._block_repo = block_repo
        self._user_query_port = user_query_port
        self._change_log_port = schedule_change_log_port
        self._pause_record_port = pause_record_port
        self._orchestrator = DominoShiftOrchestrator(
            execution_sync_port=execution_sync_port,
            block_repo=block_repo,
            availability_query_port=availability_query_port,
            calendar_connection_query_port=calendar_connection_query_port,
            domino_engine=domino_shift_engine,
        )

    async def execute_with_summary(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID,
        shift_days: int | None = None,
        confirm_soft_overflow: bool = False,
        now: datetime | None = None,
    ) -> PauseResumeRoadmapResult:
        del shift_days  # Deprecated flat-shift param superseded by availability-aware Domino Shift
        effective_now = now or datetime.now(UTC)

        effective_max_roadmaps: int | None = None
        effective_tier = "FREE"
        user_timezone = "UTC"
        if self._user_query_port is not None:
            snap = await self._user_query_port.get_user_by_id(user_id)
            if snap is not None:
                effective_tier = snap.tier
                effective_max_roadmaps = snap.max_active_roadmaps
                user_timezone = snap.timezone or "Asia/Ho_Chi_Minh"
            else:
                user_timezone = "Asia/Ho_Chi_Minh"

        learner_local_today = _resolve_learner_local_date(effective_now, user_timezone)

        async with self._uow:
            locked_roadmaps = await call_for_update(self._roadmap_repo.list_by_user_id, user_id)
            roadmap = next((r for r in locked_roadmaps if r.id == roadmap_id), None)
            if roadmap is None:
                roadmap = await call_for_update(
                    self._roadmap_repo.get_by_id_for_user, roadmap_id, user_id
                )
            if roadmap is None:
                raise RoadmapNotFoundError()

            # Strictly require PAUSED state (fixes H1 double-shift & INITIALIZED activation)
            if roadmap.status != RoadmapStatus.PAUSED:
                raise InvalidRoadmapStateTransitionError(
                    current_status=roadmap.status.value,
                    target_status=RoadmapStatus.ACTIVE.value,
                )

            previous_updated_at = roadmap.updated_at

            if locked_roadmaps:
                other_active = [
                    r
                    for r in locked_roadmaps
                    if r.id != roadmap_id and r.status == RoadmapStatus.ACTIVE
                ]
                active_count = len(other_active)
            else:
                active_count = await self._roadmap_repo.count_active_by_user_id(
                    user_id,
                    exclude_roadmap_id=roadmap_id,
                )
                active_list = await self._roadmap_repo.list_by_user_id(user_id, status="ACTIVE")
                other_active = [r for r in active_list if r.id != roadmap_id]

            # Enforce OS-02 tier cap before Domino Shift without mutating in-memory roadmap state yet
            Roadmap.validate_active_limit(
                tier=effective_tier,
                max_active_roadmaps=effective_max_roadmaps,
                current_active_count=active_count,
            )

            active_pause = (
                await self._pause_record_port.get_active_pause(roadmap_id)
                if self._pause_record_port is not None
                else None
            )

            mode: DominoShiftMode
            if active_pause is not None:
                pause_start_date = active_pause.pause_start_date
                planned_pause_end_date = active_pause.pause_end_date
                if learner_local_today <= active_pause.pause_end_date:
                    mode = "EARLY_RESUME"
                    actual_end_date = learner_local_today - timedelta(days=1)
                elif learner_local_today == active_pause.pause_end_date + timedelta(days=1):
                    mode = "ON_TIME_RESUME"
                    actual_end_date = active_pause.pause_end_date
                else:
                    mode = "LATE_RESUME"
                    actual_end_date = learner_local_today - timedelta(days=1)
            else:
                paused_at = (
                    previous_updated_at if previous_updated_at != datetime.min else effective_now
                )
                pause_start_date = _resolve_learner_local_date(paused_at, user_timezone)
                planned_pause_end_date = max(
                    pause_start_date,
                    learner_local_today - timedelta(days=1),
                )
                actual_end_date = learner_local_today - timedelta(days=1)
                mode = "LATE_RESUME"

            schedule = await call_for_update(self._schedule_repo.get_by_roadmap_id, roadmap_id)

            summary = await self._orchestrator.execute(
                user_id=user_id,
                roadmap=roadmap,
                schedule=schedule,
                other_active_roadmaps=other_active,
                mode=mode,
                pause_start_date=pause_start_date,
                pause_end_date=planned_pause_end_date,
                current_local_date=learner_local_today,
                user_timezone=user_timezone,
                confirm_soft_overflow=confirm_soft_overflow,
                effective_now=effective_now,
            )

            # Decision #2: transition PAUSED -> ACTIVE only after Domino Shift & UC-12 pass;
            # preserve roadmap.target_date and goal.target_date
            roadmap.activate(
                effective_now,
                tier=effective_tier,
                max_active_roadmaps=effective_max_roadmaps,
                current_active_count=active_count,
            )
            saved_roadmap = await self._roadmap_repo.save(roadmap)

            if self._pause_record_port is not None:
                await self._pause_record_port.complete_active_pause(
                    roadmap_id=roadmap_id,
                    actual_end_date=actual_end_date,
                    now=effective_now,
                )

            if self._change_log_port is not None:
                await self._change_log_port.log_schedule_change(
                    roadmap_id=roadmap_id,
                    schedule_id=schedule.id if schedule is not None else None,
                    trigger_type="DOMINO_SHIFT",
                    reason=(
                        f"Tiếp tục lộ trình học và tự động dời lịch cho "
                        f"{summary.affected_tasks_count} nhiệm vụ"
                    ),
                    affected_tasks_count=summary.affected_tasks_count,
                    total_shifted_minutes=summary.total_shifted_minutes,
                    counts_toward_budget=False,
                    disruption_category="LEGITIMATE_EXTERNAL_CALENDAR",
                    diff_payload={
                        "action": "ROADMAP_RESUMED",
                        "mode": summary.mode,
                        "resumed_at": effective_now.isoformat(),
                        "pause_start_date": pause_start_date.isoformat(),
                        "planned_pause_end_date": planned_pause_end_date.isoformat(),
                        "actual_end_date": actual_end_date.isoformat(),
                        "affected_blocks_count": summary.affected_blocks_count,
                        "available_days_shifted": summary.available_days_shifted,
                        "projected_end_date": (
                            summary.projected_end_date.isoformat()
                            if summary.projected_end_date is not None
                            else None
                        ),
                        "deadline_exceeded": summary.deadline_exceeded,
                        "deadline_overrun_days": summary.deadline_overrun_days,
                        "remaining_minutes_after_target": summary.remaining_minutes_after_target,
                        "protected_blocks_shifted": [
                            str(bid) for bid in summary.protected_blocks_shifted
                        ],
                        "soft_overflow_applied": summary.soft_overflow_applied,
                        "task_diffs": list(summary.task_diffs),
                        "counts_toward_budget": False,
                    },
                    now=effective_now,
                )
            await self._uow.commit()

        return PauseResumeRoadmapResult(roadmap=saved_roadmap, summary=summary)

    async def execute(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID,
        shift_days: int | None = None,
        confirm_soft_overflow: bool = False,
        now: datetime | None = None,
    ) -> Roadmap:
        result = await self.execute_with_summary(
            user_id=user_id,
            roadmap_id=roadmap_id,
            shift_days=shift_days,
            confirm_soft_overflow=confirm_soft_overflow,
            now=now,
        )
        return result.roadmap
