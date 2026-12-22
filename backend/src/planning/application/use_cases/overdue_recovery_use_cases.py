"""UC-23 / FR-ADAPT-002: the AI picks a recovery strategy, the solver places the sessions.

The result is always a DRAFT. Only the learner's Apply changes the official schedule.
"""

import asyncio
import logging
from collections.abc import Sequence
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
from src.execution.public_api import (
    ExecutionDashboardQueryPort,
    ExecutionScheduleSyncPort,
    ExistingScheduledTaskDTO,
)
from src.planning.application.dtos.planning_dtos import (
    DisruptionCategory,
    OverdueRecoveryStrategyLLMOutput,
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
from src.planning.application.ports.sse_job_port import (
    IdempotencySlotClaim,
    SseJobPort,
    claim_idempotency_slot_with_wait,
    sanitize_sse_error_details,
)
from src.planning.application.services.harness_support import load_planning_harness_context_inputs
from src.planning.application.services.overdue_recovery import (
    build_recovery_prompt,
    ensure_recovery_allowed,
)
from src.planning.application.services.roadmap_skills import (
    OVERDUE_RECOVERY_PROMPT,
    build_planning_prompt_registry,
)
from src.planning.application.use_cases.proposal_generation_use_cases import (
    build_proposal_completed_sse_data,
)
from src.planning.application.use_cases.proposal_management_use_cases import (
    build_reoptimized_draft_proposal,
)
from src.planning.domain.exceptions.planning_exceptions import RoadmapNotFoundError
from src.planning.domain.models.roadmap import Roadmap
from src.planning.domain.models.schedule import ScheduleProposal, ScheduleProposalType
from src.shared_kernel.application.harness.execution_manager import (
    AIExecutionManager,
    AIExecutionResult,
)
from src.shared_kernel.application.llm_port import LLMProviderPort
from src.shared_kernel.application.uow import AsyncUnitOfWork
from src.shared_kernel.domain.base import generate_uuid7

logger = logging.getLogger(__name__)

OVERDUE_RECOVERY_JOB = "OVERDUE_RECOVERY"
_AI_TIMEOUT_SECONDS = 40.0  # leaves room for the solver inside the 55 s budget of FR-ADAPT-002
_RECENT_CHECKINS = 10


async def _load_roadmap_day(
    *,
    user_id: UUID,
    roadmap_id: UUID,
    now: datetime,
    roadmap_repo: RoadmapRepositoryPort,
    execution_sync_port: ExecutionScheduleSyncPort,
    user_query_port: UserQueryPort,
) -> tuple[Roadmap, Sequence[ExistingScheduledTaskDTO], date]:
    roadmap = await roadmap_repo.get_by_id_for_user(roadmap_id, user_id)
    if roadmap is None:
        raise RoadmapNotFoundError()
    user = await user_query_port.get_user_by_id(user_id)
    tz = ZoneInfo(user.timezone if user is not None and user.timezone else "Asia/Ho_Chi_Minh")
    tasks = await execution_sync_port.get_tasks_for_roadmaps([roadmap_id])
    return roadmap, tasks, now.astimezone(tz).date()


class InitiateOverdueRecoveryUseCase:
    """Check the preconditions, hold one AI credit and open the job (`202 Accepted`)."""

    def __init__(
        self,
        *,
        roadmap_repo: RoadmapRepositoryPort,
        execution_sync_port: ExecutionScheduleSyncPort,
        user_query_port: UserQueryPort,
        quota_facade: QuotaFacadePort,
        sse_job_store: SseJobPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._roadmap_repo = roadmap_repo
        self._execution_sync_port = execution_sync_port
        self._user_query_port = user_query_port
        self._quota = quota_facade
        self._sse = sse_job_store
        self._uow = uow

    async def execute(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID,
        idempotency_key: str | None = None,
        now: datetime | None = None,
    ) -> SseJobTicketDTO:
        roadmap, tasks, today = await _load_roadmap_day(
            user_id=user_id,
            roadmap_id=roadmap_id,
            now=now or datetime.now(UTC),
            roadmap_repo=self._roadmap_repo,
            execution_sync_port=self._execution_sync_port,
            user_query_port=self._user_query_port,
        )
        operation = f"{OVERDUE_RECOVERY_JOB}:{roadmap_id}"
        key = (idempotency_key or "").strip() or None
        claim: IdempotencySlotClaim | None = None
        if key is not None:
            claim, existing = await claim_idempotency_slot_with_wait(
                self._sse, user_id=user_id, operation=operation, idempotency_key=key
            )
            if existing is not None:
                return SseJobTicketDTO(
                    job_id=existing.job_id,
                    reservation_id=existing.reservation_id,
                    roadmap_id=existing.roadmap_id,
                    job_type=existing.job_type,
                    status=existing.status,
                    stream_url=f"/api/v1/roadmaps/jobs/{existing.job_id}/stream",
                    is_existing=True,
                )
        token = claim.token if claim is not None else None
        job_id = generate_uuid7()
        committed = False
        try:
            ensure_recovery_allowed(roadmap, tasks, today)
            async with self._uow:
                reservation_id = await self._quota.reserve_quota(
                    user_id=user_id, operation_type=OVERDUE_RECOVERY_JOB, cost=1, ttl_seconds=120
                )
                await self._sse.create_job(
                    job_id=job_id,
                    user_id=user_id,
                    roadmap_id=roadmap_id,
                    reservation_id=reservation_id,
                    job_type=OVERDUE_RECOVERY_JOB,
                    operation=operation,
                    idempotency_key=key,
                    register_idempotency=False,
                )
                await self._sse.append_event(
                    job_id=job_id,
                    event="stage",
                    status="RESERVED",
                    data=_progress("RESERVED", 10, "Đã giữ 1 lượt AI. Đang xem các bài bị lỡ..."),
                )
                await self._uow.commit()
                committed = True
            if key is not None and token is not None:
                await self._sse.finalize_idempotency_slot(
                    user_id=user_id,
                    operation=operation,
                    idempotency_key=key,
                    token=token,
                    job_id=job_id,
                )
        except BaseException:
            if not committed and key is not None and token is not None:
                try:
                    await self._sse.release_idempotency_slot(
                        user_id=user_id, operation=operation, idempotency_key=key, token=token
                    )
                except Exception:
                    logger.warning("overdue_recovery_slot_release_failed")
            raise
        return SseJobTicketDTO(
            job_id=job_id,
            reservation_id=reservation_id,
            roadmap_id=roadmap_id,
            job_type=OVERDUE_RECOVERY_JOB,
            status="RESERVED",
            stream_url=f"/api/v1/roadmaps/jobs/{job_id}/stream",
        )


class ExecuteOverdueRecoveryUseCase:
    """Ask the AI for a strategy, let the solver place the sessions, save one DRAFT."""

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
        execution_query_port: ExecutionDashboardQueryPort,
        learner_profile_port: LearnerProfileQueryPort,
        learner_memory_port: LearnerMemoryQueryPort | None,
        user_query_port: UserQueryPort,
        calendar_connection_query_port: CalendarConnectionQueryPort | None,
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
        self._execution_query_port = execution_query_port
        self._profile_port = learner_profile_port
        self._memory_port = learner_memory_port
        self._user_query_port = user_query_port
        self._calendar_port = calendar_connection_query_port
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
        disruption_category: DisruptionCategory | None = None,
        now: datetime | None = None,
    ) -> ScheduleProposal:
        effective_now = now or datetime.now(UTC)
        try:
            ai = await self._ask_strategy(
                job_id=job_id,
                user_id=user_id,
                roadmap_id=roadmap_id,
                reservation_id=reservation_id,
                disruption_category=disruption_category,
                now=effective_now,
            )
            strategy = OverdueRecoveryStrategyLLMOutput.model_validate(ai.value)
            await self._sse.append_event(
                job_id=job_id,
                event="stage",
                status="STREAMING",
                data=_progress(
                    "VALIDATING_TIER_1_2_3", 65, "Đang xếp các buổi học bù vào giờ rảnh của bạn..."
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
                proposal_type=ScheduleProposalType.AI_RECOVERY,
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
                only_overdue_and_incomplete=True,
                recovery_strategy=strategy,
                disruption_category=disruption_category,
                source_job_id=job_id,
                on_persist=_commit_credit,
            )
        except asyncio.CancelledError:
            await asyncio.shield(
                self._fail(job_id, reservation_id, "CANCELLED", "Yêu cầu dời lịch đã bị hủy.")
            )
            raise
        except Exception as exc:
            code, message, _ = sanitize_sse_error_details(
                exc,
                default_code="OVERDUE_RECOVERY_FAILED",
                default_message=(
                    "Chưa thể dời lịch bằng AI. Lượt AI đã được hoàn lại, bạn có thể thử lại "
                    "hoặc tự dời lịch."
                ),
            )
            logger.warning(
                "overdue_recovery_failed",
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
                "delta_text": "Đã có đề xuất dời lịch để bạn xem.",
                "deltaText": "Đã có đề xuất dời lịch để bạn xem.",
            },
        )
        return view.proposal

    async def _ask_strategy(
        self,
        *,
        job_id: UUID,
        user_id: UUID,
        roadmap_id: UUID,
        reservation_id: UUID,
        disruption_category: DisruptionCategory | None,
        now: datetime,
    ) -> AIExecutionResult:
        roadmap, tasks, today = await _load_roadmap_day(
            user_id=user_id,
            roadmap_id=roadmap_id,
            now=now,
            roadmap_repo=self._roadmap_repo,
            execution_sync_port=self._execution_sync_port,
            user_query_port=self._user_query_port,
        )
        late = ensure_recovery_allowed(roadmap, tasks, today)
        profile = await self._profile_port.get_learner_profile(user_id)
        evidence = await self._execution_query_port.get_evidence_timeline(
            user_id, roadmap_id, limit=_RECENT_CHECKINS
        )
        context = await load_planning_harness_context_inputs(
            user_id=user_id,
            goal_id=roadmap.goal_id,
            query_text="",
            roadmap_ids=(roadmap_id,),
            learner_memory_port=self._memory_port,
            user_query_port=self._user_query_port,
        )
        await self._sse.append_event(
            job_id=job_id,
            event="stage",
            status="STREAMING",
            data=_progress("STREAMING", 30, "AI đang xem vì sao bạn bị trễ và chọn cách học bù..."),
        )
        template = build_planning_prompt_registry().latest(OVERDUE_RECOVERY_PROMPT.prompt_id)
        return await AIExecutionManager(
            provider=self._llm,
            quota=self._quota,
            timeout_seconds=_AI_TIMEOUT_SECONDS,
            max_retries=2,
        ).execute(
            user_id=user_id,
            operation_type=OVERDUE_RECOVERY_JOB,
            system_prompt=template.system_template,
            user_prompt=build_recovery_prompt(
                roadmap=roadmap,
                tasks=tasks,
                late=late,
                sessions=evidence.items,
                memories=context.memory_items,
                preferred_session_minutes=int(profile.opt_session_minutes),
                disruption_category=disruption_category,
                today=today,
            ),
            response_schema=OverdueRecoveryStrategyLLMOutput,
            model_name=str(getattr(self._llm, "model_identifier", "gemini-3.8-flash")),
            thinking_level=OVERDUE_RECOVERY_PROMPT.thinking_level,
            existing_reservation_id=reservation_id,
            commit_on_success=False,
            release_on_failure=False,
            prompt_template=template,
        )

    async def _fail(self, job_id: UUID, reservation_id: UUID, code: str, message: str) -> None:
        """Give the credit back, then tell the learner."""
        await self._uow.rollback()
        try:
            async with self._uow:
                await self._quota.release_reservation(reservation_id, reason=code)
                await self._uow.commit()
        except Exception as exc:
            # The stale-reservation sweeper returns the credit if this fails.
            logger.warning(
                "overdue_recovery_release_failed",
                extra={"job_id": str(job_id), "error_type": type(exc).__name__},
            )
        await self._sse.append_event(
            job_id=job_id,
            event="failed",
            status="FAILED",
            data={"stage": "FAILED", "progress": 100, "error": message, "error_code": code},
        )


def _progress(stage: str, percent: int, text: str) -> dict[str, object]:
    return {"stage": stage, "progress": percent, "delta_text": text, "deltaText": text}
