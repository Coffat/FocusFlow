"""UC-24 / FR-ADAPT-003: help a learner restart a roadmap left alone for a week or more.

The learner names the reason and the direction, the AI shapes a gentle restart, the solver places
the sessions. The result is a DRAFT; Apply clears DORMANT and counts one reset ritual.
"""

import asyncio
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from src.account.public_api import (
    AvailabilityQueryPort,
    CalendarConnectionQueryPort,
    LearnerMemoryQueryPort,
    LearnerProfileQueryPort,
    QuotaFacadePort,
    UserQueryPort,
)
from src.execution.public_api import ExecutionScheduleSyncPort, ExistingScheduledTaskDTO
from src.planning.application.dtos.planning_dtos import (
    ResetDisruptionCategory,
    ResetPlanLLMOutput,
    ResetStrategy,
    SseJobTicketDTO,
)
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
from src.planning.application.ports.sse_job_port import SseJobPort, sanitize_sse_error_details
from src.planning.application.services.ai_planning_job import (
    fail_ai_planning_job,
    job_progress,
    open_ai_planning_job,
)
from src.planning.application.services.dormancy_reader import DormancyDTO, RoadmapDormancyReader
from src.planning.application.services.harness_support import load_planning_harness_context_inputs
from src.planning.application.services.reset_ritual import (
    build_reset_prompt,
    build_reset_scenario,
    choose_deferred_milestones,
    ensure_reset_allowed,
)
from src.planning.application.services.roadmap_skills import (
    RESET_RITUAL_PROMPT,
    build_planning_prompt_registry,
)
from src.planning.application.use_cases.proposal_generation_use_cases import (
    build_proposal_completed_sse_data,
)
from src.planning.application.use_cases.proposal_management_use_cases import (
    build_reoptimized_draft_proposal,
)
from src.planning.domain.exceptions.planning_exceptions import RoadmapNotFoundError
from src.planning.domain.models.milestone import Milestone
from src.planning.domain.models.roadmap import Roadmap
from src.planning.domain.models.schedule import ScheduleProposal, ScheduleProposalType
from src.shared_kernel.application.harness.execution_manager import (
    AIExecutionManager,
    AIExecutionResult,
)
from src.shared_kernel.application.llm_port import LLMProviderPort
from src.shared_kernel.application.uow import AsyncUnitOfWork

logger = logging.getLogger(__name__)

RESET_RITUAL_JOB = "RESET_RITUAL"
# `ai_usage_logs.action_type` has no reset value; both are recovery work on an existing plan.
_QUOTA_OPERATION = "OVERDUE_RECOVERY"
_AI_TIMEOUT_SECONDS = 40.0


@dataclass(frozen=True, slots=True)
class ResetChoice:
    """What the learner picked in steps 2 and 3 of the ritual."""

    strategy: ResetStrategy
    disruption_category: ResetDisruptionCategory
    target_date: date | None = None


@dataclass(frozen=True, slots=True)
class _ResetState:
    roadmap: Roadmap
    tasks: Sequence[ExistingScheduledTaskDTO]
    milestones: Sequence[Milestone]
    dormancy: DormancyDTO
    today: date


async def _load_state(
    *,
    user_id: UUID,
    roadmap_id: UUID,
    now: datetime,
    roadmap_repo: RoadmapRepositoryPort,
    milestone_repo: MilestoneRepositoryPort,
    execution_sync_port: ExecutionScheduleSyncPort,
    user_query_port: UserQueryPort,
    dormancy_reader: RoadmapDormancyReader,
) -> _ResetState:
    roadmap = await roadmap_repo.get_by_id_for_user(roadmap_id, user_id)
    if roadmap is None:
        raise RoadmapNotFoundError()
    user = await user_query_port.get_user_by_id(user_id)
    tz = ZoneInfo(user.timezone if user is not None and user.timezone else "Asia/Ho_Chi_Minh")
    dormancy = await dormancy_reader.read(user_id=user_id, roadmaps=[roadmap], now=now)
    return _ResetState(
        roadmap=roadmap,
        tasks=await execution_sync_port.get_tasks_for_roadmaps([roadmap_id]),
        milestones=await milestone_repo.list_by_roadmap_id(roadmap_id),
        dormancy=dormancy.get(roadmap_id, DormancyDTO()),
        today=now.astimezone(tz).date(),
    )


def _check(state: _ResetState, choice: ResetChoice) -> None:
    ensure_reset_allowed(
        roadmap=state.roadmap,
        dormancy=state.dormancy,
        milestones=state.milestones,
        tasks=state.tasks,
        strategy=choice.strategy,
        target_date=choice.target_date,
        today=state.today,
    )


class InitiateResetRitualUseCase:
    """Check the preconditions, hold one AI credit and open the job (`202 Accepted`)."""

    def __init__(
        self,
        *,
        roadmap_repo: RoadmapRepositoryPort,
        milestone_repo: MilestoneRepositoryPort,
        execution_sync_port: ExecutionScheduleSyncPort,
        user_query_port: UserQueryPort,
        dormancy_reader: RoadmapDormancyReader,
        quota_facade: QuotaFacadePort,
        sse_job_store: SseJobPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._roadmap_repo = roadmap_repo
        self._milestone_repo = milestone_repo
        self._execution_sync_port = execution_sync_port
        self._user_query_port = user_query_port
        self._dormancy = dormancy_reader
        self._quota = quota_facade
        self._sse = sse_job_store
        self._uow = uow

    async def execute(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID,
        choice: ResetChoice,
        idempotency_key: str | None = None,
        now: datetime | None = None,
    ) -> SseJobTicketDTO:
        state = await _load_state(
            user_id=user_id,
            roadmap_id=roadmap_id,
            now=now or datetime.now(UTC),
            roadmap_repo=self._roadmap_repo,
            milestone_repo=self._milestone_repo,
            execution_sync_port=self._execution_sync_port,
            user_query_port=self._user_query_port,
            dormancy_reader=self._dormancy,
        )
        return await open_ai_planning_job(
            user_id=user_id,
            roadmap_id=roadmap_id,
            job_type=RESET_RITUAL_JOB,
            operation_type=_QUOTA_OPERATION,
            reserved_message="Đã giữ 1 lượt AI. Đang xem lại lộ trình của bạn...",
            check_allowed=lambda: _check(state, choice),
            idempotency_key=idempotency_key,
            quota=self._quota,
            sse=self._sse,
            uow=self._uow,
        )


class ExecuteResetRitualUseCase:
    """Ask the AI for a restart plan, check it, let the solver place the sessions, save a DRAFT."""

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
        learner_memory_port: LearnerMemoryQueryPort | None,
        user_query_port: UserQueryPort,
        calendar_connection_query_port: CalendarConnectionQueryPort | None,
        dormancy_reader: RoadmapDormancyReader,
        quota_facade: QuotaFacadePort,
        llm_provider: LLMProviderPort,
        sse_job_store: SseJobPort,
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
        self._memory_port = learner_memory_port
        self._user_query_port = user_query_port
        self._calendar_port = calendar_connection_query_port
        self._dormancy = dormancy_reader
        self._quota = quota_facade
        self._llm = llm_provider
        self._sse = sse_job_store
        self._uow = uow

    async def execute(
        self,
        *,
        job_id: UUID,
        user_id: UUID,
        roadmap_id: UUID,
        reservation_id: UUID,
        choice: ResetChoice,
        now: datetime | None = None,
    ) -> ScheduleProposal:
        effective_now = now or datetime.now(UTC)
        try:
            state = await _load_state(
                user_id=user_id,
                roadmap_id=roadmap_id,
                now=effective_now,
                roadmap_repo=self._roadmap_repo,
                milestone_repo=self._milestone_repo,
                execution_sync_port=self._execution_sync_port,
                user_query_port=self._user_query_port,
                dormancy_reader=self._dormancy,
            )
            _check(state, choice)
            ai = await self._ask_plan(
                job_id=job_id,
                user_id=user_id,
                reservation_id=reservation_id,
                state=state,
                choice=choice,
            )
            plan = ResetPlanLLMOutput.model_validate(ai.value)
            deferred: list[Milestone] = []
            deferral_changed = False
            if choice.strategy == "RESCOPE":
                deferred, deferral_changed = choose_deferred_milestones(
                    suggested_orders=plan.deferred_milestone_orders,
                    milestones=state.milestones,
                    tasks=state.tasks,
                    dependencies=await self._execution_sync_port.get_task_dependencies_for_roadmap(
                        roadmap_id
                    ),
                )
            await self._sse.append_event(
                job_id=job_id,
                event="stage",
                status="STREAMING",
                data=job_progress(
                    "VALIDATING_TIER_1_2_3", 65, "Đang xếp lại các buổi học vào giờ rảnh của bạn..."
                ),
            )

            async def _commit_credit(_: ScheduleProposal) -> None:
                await self._quota.commit_reservation(
                    reservation_id,
                    prompt_tokens=ai.prompt_tokens,
                    completion_tokens=max(ai.completion_tokens, ai.thinking_tokens),
                    model_name=ai.model_id
                    or str(getattr(self._llm, "model_identifier", "gemini-3.8-flash")),
                )

            view = await build_reoptimized_draft_proposal(
                user_id=user_id,
                roadmap_id=roadmap_id,
                proposal_type=ScheduleProposalType.POST_FAILURE_RESET,
                start_date_anchor=effective_now.date(),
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
                source_job_id=job_id,
                on_persist=_commit_credit,
                scenario=build_reset_scenario(
                    plan=plan,
                    strategy=choice.strategy,
                    disruption_category=choice.disruption_category,
                    target_date=choice.target_date,
                    deferred=deferred,
                    deferral_changed=deferral_changed,
                    tasks=state.tasks,
                    idle_days=state.dormancy.idle_days,
                    today=state.today,
                ),
            )
        except asyncio.CancelledError:
            await asyncio.shield(
                self._fail(job_id, reservation_id, "CANCELLED", "Yêu cầu khởi động lại đã bị hủy.")
            )
            raise
        except Exception as exc:
            code, message, _ = sanitize_sse_error_details(
                exc,
                default_code="RESET_RITUAL_FAILED",
                default_message=(
                    "Chưa thể lập kế hoạch khởi động lại. Lượt AI đã được hoàn lại, bạn có thể "
                    "thử lại."
                ),
            )
            logger.warning(
                "reset_ritual_failed",
                extra={"job_id": str(job_id), "error_code": code, "error_type": type(exc).__name__},
            )
            await self._fail(job_id, reservation_id, code, message)
            raise

        await self._sse.append_event(
            job_id=job_id,
            event="completed",
            status="COMPLETED",
            data=build_proposal_completed_sse_data(
                view.proposal, soft_overflow_warnings=view.soft_overflow_warnings
            )
            | {
                "delta_text": "Đã có kế hoạch khởi động lại để bạn xem.",
                "deltaText": "Đã có kế hoạch khởi động lại để bạn xem.",
            },
        )
        return view.proposal

    async def _ask_plan(
        self,
        *,
        job_id: UUID,
        user_id: UUID,
        reservation_id: UUID,
        state: _ResetState,
        choice: ResetChoice,
    ) -> AIExecutionResult:
        profile = await self._profile_port.get_learner_profile(user_id)
        context = await load_planning_harness_context_inputs(
            user_id=user_id,
            goal_id=state.roadmap.goal_id,
            query_text="",
            roadmap_ids=(state.roadmap.id,),
            learner_memory_port=self._memory_port,
            user_query_port=self._user_query_port,
        )
        await self._sse.append_event(
            job_id=job_id,
            event="stage",
            status="STREAMING",
            data=job_progress(
                "STREAMING", 30, "AI đang chọn cách bắt đầu lại nhẹ nhàng cho bạn..."
            ),
        )
        template = build_planning_prompt_registry().latest(RESET_RITUAL_PROMPT.prompt_id)
        return await AIExecutionManager(
            provider=self._llm,
            quota=self._quota,
            timeout_seconds=_AI_TIMEOUT_SECONDS,
            max_retries=2,
        ).execute(
            user_id=user_id,
            operation_type=_QUOTA_OPERATION,
            system_prompt=template.system_template,
            user_prompt=build_reset_prompt(
                roadmap=state.roadmap,
                milestones=state.milestones,
                tasks=state.tasks,
                dormancy=state.dormancy,
                memories=context.memory_items,
                preferred_session_minutes=int(profile.opt_session_minutes),
                strategy=choice.strategy,
                disruption_category=choice.disruption_category,
                target_date=choice.target_date,
                today=state.today,
            ),
            response_schema=ResetPlanLLMOutput,
            model_name=str(getattr(self._llm, "model_identifier", "gemini-3.8-flash")),
            thinking_level=RESET_RITUAL_PROMPT.thinking_level,
            existing_reservation_id=reservation_id,
            commit_on_success=False,
            release_on_failure=False,
            prompt_template=template,
        )

    async def _fail(self, job_id: UUID, reservation_id: UUID, code: str, message: str) -> None:
        await fail_ai_planning_job(
            job_id=job_id,
            reservation_id=reservation_id,
            code=code,
            message=message,
            quota=self._quota,
            sse=self._sse,
            uow=self._uow,
        )
