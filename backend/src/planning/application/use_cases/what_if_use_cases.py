"""UC-PLAN-06 / FR-PLAN-002: try a different pace or deadline without touching the real schedule.

Only the scheduler runs, so a simulation costs no AI credit. The result is a DRAFT; the learner's
availability is never written, and a new target date is saved only on Apply.
"""

from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from src.account.public_api import (
    AvailabilityQueryPort,
    CalendarConnectionQueryPort,
    LearnerProfileQueryPort,
    UserQueryPort,
)
from src.execution.public_api import ExecutionScheduleSyncPort
from src.planning.application.dtos.planning_dtos import ScheduleProposalViewDTO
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
from src.planning.application.services.schedule_scenario import (
    ScenarioOutcome,
    ScheduleScenario,
)
from src.planning.application.use_cases.proposal_management_use_cases import (
    build_reoptimized_draft_proposal,
)
from src.planning.domain.exceptions.planning_exceptions import (
    PlanningDomainError,
    RoadmapNotFoundError,
    UnappliedDraftExistsError,
)
from src.planning.domain.models.roadmap import RoadmapStatus
from src.planning.domain.models.schedule import ScheduleProposalType
from src.planning.domain.services.validation_types import parse_iso_date
from src.shared_kernel.application.uow import AsyncUnitOfWork


def summarize_what_if(
    outcome: ScenarioOutcome,
    *,
    daily_minutes: int | None,
    target_date: date | None,
    current_target_date: date | None,
) -> dict[str, Any]:
    """The finish date now against the finish date in the scenario."""
    current_days = [
        t.scheduled_date
        for t in outcome.roadmap_tasks
        if t.status in ("TODO", "IN_PROGRESS") and t.scheduled_date is not None
    ]
    new_days = [d for b in outcome.schedule_blocks if (d := parse_iso_date(b.get("block_date")))]
    current_end = max(current_days, default=None)
    projected_end = max(new_days, default=None)
    deadline = target_date or current_target_date
    return {
        "daily_minutes": daily_minutes,
        "target_date": target_date.isoformat() if target_date else None,
        "current_target_date": current_target_date.isoformat() if current_target_date else None,
        "current_end_date": current_end.isoformat() if current_end else None,
        "projected_end_date": projected_end.isoformat() if projected_end else None,
        "end_date_shift_days": (
            (projected_end - current_end).days if projected_end and current_end else None
        ),
        "days_before_target": (deadline - projected_end).days
        if deadline and projected_end
        else None,
        "unscheduled_count": outcome.unscheduled_count,
        "study_days_count": len(set(new_days)),
        "availability_mode": outcome.availability_mode,
        # False: the learner must change their real free time before this draft can be applied.
        "fits_current_availability": outcome.fits_current_availability,
    }


class SimulateWhatIfUseCase:
    def __init__(
        self,
        *,
        goal_repo: GoalRepositoryPort,
        roadmap_repo: RoadmapRepositoryPort,
        milestone_repo: MilestoneRepositoryPort,
        proposal_repo: ScheduleProposalRepositoryPort,
        schedule_repo: OfficialScheduleRepositoryPort,
        block_repo: ScheduleBlockRepositoryPort,
        availability_query_port: AvailabilityQueryPort,
        execution_sync_port: ExecutionScheduleSyncPort,
        learner_profile_port: LearnerProfileQueryPort,
        user_query_port: UserQueryPort,
        calendar_connection_query_port: CalendarConnectionQueryPort | None,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._goal_repo = goal_repo
        self._roadmap_repo = roadmap_repo
        self._milestone_repo = milestone_repo
        self._proposal_repo = proposal_repo
        self._schedule_repo = schedule_repo
        self._block_repo = block_repo
        self._availability_port = availability_query_port
        self._execution_sync_port = execution_sync_port
        self._profile_port = learner_profile_port
        self._user_query_port = user_query_port
        self._calendar_port = calendar_connection_query_port
        self._uow = uow

    async def execute(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID,
        daily_minutes: int | None = None,
        target_date: date | None = None,
        replace_existing_draft: bool = False,
        now: datetime | None = None,
    ) -> ScheduleProposalViewDTO:
        effective_now = now or datetime.now(UTC)
        roadmap = await self._roadmap_repo.get_by_id_for_user(roadmap_id, user_id)
        if roadmap is None:
            raise RoadmapNotFoundError()
        if roadmap.status is not RoadmapStatus.ACTIVE:
            raise PlanningDomainError(
                message="Chỉ có thể thử kịch bản cho lộ trình đang học.",
                code="ROADMAP_NOT_ACTIVE",
            )
        if daily_minutes is None and target_date is None:
            raise PlanningDomainError(
                message="Hãy nhập số phút học mỗi ngày hoặc ngày mục tiêu muốn thử.",
                code="WHAT_IF_ASSUMPTION_REQUIRED",
            )
        user = await self._user_query_port.get_user_by_id(user_id)
        tz = ZoneInfo(user.timezone if user is not None and user.timezone else "Asia/Ho_Chi_Minh")
        if target_date is not None and target_date <= effective_now.astimezone(tz).date():
            raise PlanningDomainError(
                message="Ngày mục tiêu muốn thử phải sau hôm nay.",
                code="WHAT_IF_TARGET_DATE_IN_PAST",
            )
        # One draft per roadmap: a simulation must not silently discard work the learner is reviewing.
        draft = await self._proposal_repo.get_current_draft(roadmap_id)
        if (
            draft is not None
            and draft.proposal_type is not ScheduleProposalType.WHAT_IF_SIMULATION
            and not replace_existing_draft
        ):
            raise UnappliedDraftExistsError()

        current_target_date = roadmap.target_date
        return await build_reoptimized_draft_proposal(
            user_id=user_id,
            roadmap_id=roadmap_id,
            proposal_type=ScheduleProposalType.WHAT_IF_SIMULATION,
            start_date_anchor=max(effective_now.date(), roadmap.start_date or effective_now.date()),
            roadmap_repo=self._roadmap_repo,
            milestone_repo=self._milestone_repo,
            proposal_repo=self._proposal_repo,
            availability_port=self._availability_port,
            execution_sync_port=self._execution_sync_port,
            uow=self._uow,
            learner_profile_port=self._profile_port,
            user_query_port=self._user_query_port,
            block_repo=self._block_repo,
            calendar_connection_query_port=self._calendar_port,
            schedule_repo=self._schedule_repo,
            goal_repo=self._goal_repo,
            effective_now=effective_now,
            scenario=ScheduleScenario(
                summary_key="what_if",
                summarize=lambda outcome: summarize_what_if(
                    outcome,
                    daily_minutes=daily_minutes,
                    target_date=target_date,
                    current_target_date=current_target_date,
                ),
                target_date=target_date,
                daily_minutes=daily_minutes,
            ),
        )
