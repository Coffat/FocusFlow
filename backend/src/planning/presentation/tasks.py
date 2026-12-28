import asyncio
import inspect
import logging
import time
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.evaluation.public_api import create_pause_record_port
from src.planning.application.dtos.planning_dtos import DisruptionCategory
from src.planning.application.ports.sse_job_port import SseJobPort, sanitize_sse_error_details
from src.planning.application.use_cases.overdue_recovery_use_cases import OVERDUE_RECOVERY_JOB
from src.planning.application.use_cases.reset_ritual_use_cases import (
    RESET_RITUAL_JOB,
    ResetChoice,
)
from src.planning.application.use_cases.roadmap_management_use_cases import (
    _resolve_learner_local_date,
)
from src.planning.domain.exceptions.planning_exceptions import (
    ActiveRoadmapLimitExceededError,
    InvalidRoadmapStateTransitionError,
    ProposalValidationGateError,
    SoftOverflowConfirmationRequiredError,
)
from src.planning.domain.models.roadmap import RoadmapStatus
from src.planning.domain.models.schedule import ScheduleProposalStatus
from src.planning.presentation.deps import (
    get_execute_milestone_generation_use_case,
    get_execute_overdue_recovery_use_case,
    get_execute_reset_ritual_use_case,
    get_execute_schedule_proposal_generation_use_case,
    get_goal_repository,
    get_grounded_resource_discovery,
    get_handle_availability_updated_event_use_case,
    get_handle_milestone_proof_graded_event_use_case,
    get_handle_milestone_proof_opened_event_use_case,
    get_handle_user_downgraded_to_free_event_use_case,
    get_handle_weekly_review_completed_event_use_case,
    get_ingest_knowledge_source_use_case,
    get_knowledge_base_repository,
    get_knowledge_file_store,
    get_knowledge_source_repository,
    get_llm_provider,
    get_milestone_repository,
    get_official_schedule_repository,
    get_planning_availability_query_port,
    get_planning_calendar_connection_query_port,
    get_planning_domino_shift_engine,
    get_planning_embedding_provider,
    get_planning_execution_sync_port,
    get_planning_learner_memory_port,
    get_planning_learner_profile_port,
    get_planning_outbox_repository,
    get_planning_pause_record_port,
    get_planning_quota_facade,
    get_planning_schedule_change_log_port,
    get_planning_uow,
    get_planning_user_query_port,
    get_planning_workflow_repository,
    get_resume_roadmap_use_case,
    get_roadmap_repository,
    get_schedule_block_repository,
    get_schedule_proposal_repository,
    get_sse_job_store,
)
from src.planning.presentation.schemas.planning_schemas import ResetRitualRequest
from src.shared_kernel.application.llm_port import LLMProviderPort
from src.shared_kernel.infrastructure.database.session import async_session_factory
from src.shared_kernel.infrastructure.outbox.relay import register_outbox_handler
from src.shared_kernel.infrastructure.outbox.repository import SqlAlchemyOutboxRepository
from src.shared_kernel.infrastructure.sse.job_store import TERMINAL_JOB_STATUSES
from src.shared_kernel.infrastructure.worker.broker import (
    broker,
    get_registered_dependency_overrides,
)

logger = logging.getLogger(__name__)
_broker_retry_after: float = 0.0


async def _resolve_dep[T](
    dep_fn: Callable[..., Any], default_factory: Callable[[], T | Awaitable[T]]
) -> T:
    override = get_registered_dependency_overrides().get(dep_fn)
    if override is not None:
        value = override()
        if inspect.isawaitable(value):
            return cast("T", await value)
        return cast("T", value)
    value = default_factory()
    if inspect.isawaitable(value):
        return cast("T", await value)
    return value


@broker.task
async def execute_ai_roadmap_generation(
    job_id: str,
    reservation_id: str,
    user_id: str | None = None,
    roadmap_id: str | None = None,
    job_type: str = "SCHEDULE_PROPOSAL_GEN",
    additional_context: str | None = None,
) -> None:
    """Taskiq background task calling the same Planning Use Case as inline execution (ADR-004/005)."""
    if not user_id or not roadmap_id:
        return

    async with async_session_factory() as session:
        uow = get_planning_uow(session)
        quota_facade = get_planning_quota_facade(session)
        sse_store: SseJobPort | None = None
        execute_started = False

        try:
            goal_repo = get_goal_repository(session)
            roadmap_repo = get_roadmap_repository(session)
            milestone_repo = get_milestone_repository(session)
            llm_provider: LLMProviderPort = await _resolve_dep(get_llm_provider, get_llm_provider)
            sse_store = await _resolve_dep(get_sse_job_store, get_sse_job_store)
            knowledge_base = get_knowledge_base_repository(session)
            learner_memory_port = get_planning_learner_memory_port(session)
            knowledge_source_repo = get_knowledge_source_repository(session)
            embedding_provider = await _resolve_dep(
                get_planning_embedding_provider,
                get_planning_embedding_provider,
            )
            workflow_repo = get_planning_workflow_repository(session)

            if job_type.upper().startswith("MILESTONE_GEN"):
                avail_port = get_planning_availability_query_port(session)
                exec_sync_port = get_planning_execution_sync_port(session)
                block_repo = get_schedule_block_repository(session)
                user_query_port = get_planning_user_query_port(session)
                cal_conn_port = get_planning_calendar_connection_query_port(session)
                proposal_repo = get_schedule_proposal_repository(session)
                ms_uc = get_execute_milestone_generation_use_case(
                    goal_repo=goal_repo,
                    roadmap_repo=roadmap_repo,
                    milestone_repo=milestone_repo,
                    quota_facade=quota_facade,
                    llm_provider=llm_provider,
                    sse_job_store=sse_store,
                    uow=uow,
                    knowledge_base=knowledge_base,
                    learner_memory_port=learner_memory_port,
                    knowledge_source_repo=knowledge_source_repo,
                    embedding_provider=embedding_provider,
                    workflow_repo=workflow_repo,
                    availability_query_port=avail_port,
                    execution_sync_port=exec_sync_port,
                    block_repo=block_repo,
                    user_query_port=user_query_port,
                    calendar_connection_query_port=cal_conn_port,
                    proposal_repo=proposal_repo,
                )
                execute_started = True
                await ms_uc.execute(
                    job_id=UUID(job_id),
                    user_id=UUID(user_id),
                    roadmap_id=UUID(roadmap_id),
                    reservation_id=UUID(reservation_id),
                    generation_strategy=(
                        job_type.split(":", 1)[1] if ":" in job_type else "FULL_SCOPE"
                    ),
                    additional_context=additional_context,
                )
            elif job_type == OVERDUE_RECOVERY_JOB:
                recovery_uc = get_execute_overdue_recovery_use_case(
                    session, llm_provider=llm_provider, sse_job_store=sse_store, uow=uow
                )
                execute_started = True
                await recovery_uc.execute(
                    job_id=UUID(job_id),
                    user_id=UUID(user_id),
                    roadmap_id=UUID(roadmap_id),
                    reservation_id=UUID(reservation_id),
                    disruption_category=cast("DisruptionCategory | None", additional_context),
                )
            elif job_type == RESET_RITUAL_JOB:
                request = ResetRitualRequest.model_validate_json(additional_context or "{}")
                reset_uc = get_execute_reset_ritual_use_case(
                    session, llm_provider=llm_provider, sse_job_store=sse_store, uow=uow
                )
                execute_started = True
                await reset_uc.execute(
                    job_id=UUID(job_id),
                    user_id=UUID(user_id),
                    roadmap_id=UUID(roadmap_id),
                    reservation_id=UUID(reservation_id),
                    choice=ResetChoice(
                        strategy=request.strategy,
                        disruption_category=request.disruption_category,
                        target_date=request.target_date,
                    ),
                )
            else:
                proposal_repo = get_schedule_proposal_repository(session)
                avail_port = get_planning_availability_query_port(session)
                profile_port = get_planning_learner_profile_port(session)
                exec_sync_port = get_planning_execution_sync_port(session)
                user_query_port = get_planning_user_query_port(session)
                block_repo = get_schedule_block_repository(session)
                cal_conn_port = get_planning_calendar_connection_query_port(session)
                grounded_discovery = await _resolve_dep(
                    get_grounded_resource_discovery,
                    get_grounded_resource_discovery,
                )
                prop_uc = get_execute_schedule_proposal_generation_use_case(
                    goal_repo=goal_repo,
                    roadmap_repo=roadmap_repo,
                    milestone_repo=milestone_repo,
                    proposal_repo=proposal_repo,
                    availability_query_port=avail_port,
                    learner_profile_port=profile_port,
                    execution_sync_port=exec_sync_port,
                    quota_facade=quota_facade,
                    llm_provider=llm_provider,
                    sse_job_store=sse_store,
                    uow=uow,
                    knowledge_base=knowledge_base,
                    user_query_port=user_query_port,
                    block_repo=block_repo,
                    learner_memory_port=learner_memory_port,
                    knowledge_source_repo=knowledge_source_repo,
                    embedding_provider=embedding_provider,
                    workflow_repo=workflow_repo,
                    calendar_connection_query_port=cal_conn_port,
                    grounded_resource_discovery=grounded_discovery,
                )
                execute_started = True
                await prop_uc.execute(
                    job_id=UUID(job_id),
                    user_id=UUID(user_id),
                    roadmap_id=UUID(roadmap_id),
                    reservation_id=UUID(reservation_id),
                )
        except asyncio.CancelledError:
            if not execute_started:

                async def _release_setup_cancel() -> None:
                    await session.rollback()
                    async with uow:
                        await quota_facade.release_reservation(
                            UUID(reservation_id),
                            reason="CANCELLED",
                        )
                        await uow.commit()

                try:
                    await asyncio.shield(_release_setup_cancel())
                except Exception:
                    logger.warning(
                        "Failed to release reservation %s during task cancellation",
                        reservation_id,
                    )
            raise
        except Exception as exc:
            logger.exception("Background AI roadmap generation failed for job %s", job_id)
            error_code, error_message, error_details = sanitize_sse_error_details(exc)
            if not execute_started:
                try:
                    await session.rollback()
                    async with uow:
                        await quota_facade.release_reservation(
                            UUID(reservation_id),
                            reason=error_code,
                        )
                        await uow.commit()
                except Exception:
                    logger.warning(
                        "Failed to release reservation %s after setup error for job %s",
                        reservation_id,
                        job_id,
                    )

            try:
                if sse_store is None:
                    sse_store = await _resolve_dep(get_sse_job_store, get_sse_job_store)
                already_terminal = False
                try:
                    existing_job = await sse_store.get_job_for_user(
                        job_id=UUID(job_id),
                        user_id=UUID(user_id),
                    )
                    already_terminal = existing_job.status in TERMINAL_JOB_STATUSES or any(
                        ev.event in ("completed", "failed") for ev in existing_job.events
                    )
                except Exception:
                    already_terminal = False

                if not already_terminal and execute_started and job_type != "MILESTONE_GEN":
                    try:
                        check_repo = get_schedule_proposal_repository(session)
                        if check_repo is not None:
                            draft = await check_repo.get_current_draft(UUID(roadmap_id))
                            if (
                                draft is not None
                                and draft.status == ScheduleProposalStatus.DRAFT
                                and draft.user_id == UUID(user_id)
                                and str(draft.proposal_data.get("source_job_id") or "")
                                == str(job_id)
                            ):
                                already_terminal = True
                    except Exception:
                        pass

                if not already_terminal:
                    failed_data: dict[str, Any] = {
                        "stage": "FAILED",
                        "progress": 100,
                        "error": error_message,
                        "error_code": error_code,
                    }
                    for detail_key, detail_val in error_details.items():
                        failed_data.setdefault(detail_key, detail_val)
                    if error_details:
                        failed_data["details"] = dict(error_details)
                    await sse_store.append_event(
                        job_id=UUID(job_id),
                        event="failed",
                        status="FAILED",
                        data=failed_data,
                    )
            except Exception:
                pass


@broker.task
async def ingest_knowledge_source(source_id: str, user_id: str) -> None:
    """Run the same secure ingestion use case outside the request lifecycle."""
    async with async_session_factory() as session:
        embedding_provider = await _resolve_dep(
            get_planning_embedding_provider,
            get_planning_embedding_provider,
        )
        use_case = get_ingest_knowledge_source_use_case(
            source_repository=get_knowledge_source_repository(session),
            file_store=get_knowledge_file_store(),
            embedding_provider=embedding_provider,
            uow=get_planning_uow(session),
        )
        await use_case.execute(source_id=UUID(source_id), user_id=UUID(user_id))


async def dispatch_ai_roadmap_generation(
    *,
    job_id: str,
    reservation_id: str,
    user_id: str,
    roadmap_id: str,
    job_type: str,
    additional_context: str | None = None,
) -> None:
    """Enqueue Taskiq job with bounded broker probe and direct fallback when broker unreachable."""
    global _broker_retry_after
    if time.monotonic() >= _broker_retry_after:
        try:
            await asyncio.wait_for(
                execute_ai_roadmap_generation.kiq(
                    job_id=job_id,
                    reservation_id=reservation_id,
                    user_id=user_id,
                    roadmap_id=roadmap_id,
                    job_type=job_type,
                    additional_context=additional_context,
                ),
                timeout=0.5,
            )
            return
        except Exception as exc:
            _broker_retry_after = time.monotonic() + 30.0
            logger.warning(
                "Taskiq dispatch failed for roadmap job %s (%s); running direct execution fallback",
                job_id,
                exc,
            )
    await execute_ai_roadmap_generation(
        job_id=job_id,
        reservation_id=reservation_id,
        user_id=user_id,
        roadmap_id=roadmap_id,
        job_type=job_type,
        additional_context=additional_context,
    )


async def dispatch_ingest_knowledge_source(*, source_id: str, user_id: str) -> None:
    """Enqueue knowledge ingestion Taskiq job with direct fallback when broker unreachable."""
    global _broker_retry_after
    if time.monotonic() >= _broker_retry_after:
        try:
            await asyncio.wait_for(
                ingest_knowledge_source.kiq(source_id, user_id),
                timeout=0.5,
            )
            return
        except Exception as exc:
            _broker_retry_after = time.monotonic() + 30.0
            logger.warning(
                "Taskiq dispatch failed for knowledge source %s (%s); running inline ingestion",
                source_id,
                exc,
            )
    try:
        await ingest_knowledge_source(source_id=source_id, user_id=user_id)
    except Exception:
        logger.exception(
            "Inline knowledge source ingestion failed for source %s (status persisted by use case)",
            source_id,
        )


@broker.task
async def consume_availability_updated_event(
    event_id: str,
    user_id: str,
    availability_mode: str | None = None,
    occurred_at: str | None = None,
) -> int:
    """Idempotent Taskiq consumer for `AvailabilityUpdatedEvent` refreshing preliminary feasibility."""
    _ = availability_mode
    async with async_session_factory() as session:
        uc = get_handle_availability_updated_event_use_case(
            roadmap_repo=get_roadmap_repository(session),
            milestone_repo=get_milestone_repository(session),
            proposal_repo=get_schedule_proposal_repository(session),
            availability_query_port=get_planning_availability_query_port(session),
            outbox_repo=get_planning_outbox_repository(session),
            uow=get_planning_uow(session),
            goal_repo=get_goal_repository(session),
            execution_sync_port=get_planning_execution_sync_port(session),
            block_repo=get_schedule_block_repository(session),
            user_query_port=get_planning_user_query_port(session),
            calendar_connection_query_port=get_planning_calendar_connection_query_port(session),
        )
        return await uc.execute(
            event_id=UUID(event_id),
            user_id=UUID(user_id),
            occurred_at=_parse_iso_datetime(occurred_at),
        )


@broker.task
async def consume_weekly_review_completed_event(
    event_id: str,
    user_id: str,
    roadmap_id: str | None = None,
) -> int:
    """Idempotent Taskiq consumer for `WeeklyReviewCompleted` resetting `weekly_reschedule_used = 0` (FR-REPORT-002)."""
    cleaned_rid = (roadmap_id or "").strip() or None
    async with async_session_factory() as session:
        uc = get_handle_weekly_review_completed_event_use_case(
            roadmap_repo=get_roadmap_repository(session),
            outbox_repo=get_planning_outbox_repository(session),
            uow=get_planning_uow(session),
        )
        return await uc.execute(
            event_id=UUID(event_id),
            user_id=UUID(user_id),
            roadmap_id=UUID(cleaned_rid) if cleaned_rid is not None else None,
        )


@broker.task
async def consume_milestone_proof_graded_event(
    event_id: str,
    user_id: str,
    milestone_id: str,
    passed: bool,
) -> bool:
    """Idempotent Taskiq consumer for `MilestoneProofGraded` setting `milestones.proof_status`."""
    async with async_session_factory() as session:
        uc = get_handle_milestone_proof_graded_event_use_case(
            milestone_repo=get_milestone_repository(session),
            roadmap_repo=get_roadmap_repository(session),
            outbox_repo=get_planning_outbox_repository(session),
            uow=get_planning_uow(session),
        )
        return await uc.execute(
            event_id=UUID(event_id),
            user_id=UUID(user_id),
            milestone_id=UUID(milestone_id),
            passed=bool(passed),
        )


@broker.task
async def consume_milestone_proof_opened_event(
    event_id: str,
    user_id: str,
    milestone_id: str,
    opened_at: str,
) -> bool:
    """Idempotent Taskiq consumer for `MilestoneProofOpened` moving `milestones.proof_status` to PENDING_REVIEW."""
    async with async_session_factory() as session:
        uc = get_handle_milestone_proof_opened_event_use_case(
            milestone_repo=get_milestone_repository(session),
            roadmap_repo=get_roadmap_repository(session),
            outbox_repo=get_planning_outbox_repository(session),
            uow=get_planning_uow(session),
        )
        return await uc.execute(
            event_id=UUID(event_id),
            user_id=UUID(user_id),
            milestone_id=UUID(milestone_id),
            opened_at=_parse_iso_datetime(opened_at) or datetime.now(UTC),
        )


def _parse_iso_datetime(raw: Any) -> datetime | None:
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


@broker.task
async def consume_user_downgraded_to_free_event(
    event_id: str,
    user_id: str,
    max_active_roadmaps: int = 3,
    expired_at: str | None = None,
    session_factory: Callable[[], AbstractAsyncContextManager[AsyncSession]] | None = None,
) -> int:
    """Idempotent Taskiq consumer for `UserDowngradedToFreeEvent` enforcing EDF active cap (UC-ACC-10, BR-DOWN-01/02)."""
    factory = session_factory or async_session_factory
    async with factory() as session:
        uc = get_handle_user_downgraded_to_free_event_use_case(
            roadmap_repo=get_roadmap_repository(session),
            outbox_repo=get_planning_outbox_repository(session),
            uow=get_planning_uow(session),
            schedule_change_log_port=get_planning_schedule_change_log_port(session),
            schedule_repo=get_official_schedule_repository(session),
        )
        return await uc.execute(
            event_id=UUID(event_id),
            user_id=UUID(user_id),
            max_active_roadmaps=max_active_roadmaps,
            expired_at=_parse_iso_datetime(expired_at),
        )


@broker.task(schedule=[{"cron": "15 * * * *"}])
async def auto_resume_expired_paused_roadmaps(
    *,
    session_factory: Callable[[], AbstractAsyncContextManager[AsyncSession]] | None = None,
    now: datetime | None = None,
) -> int:
    """Hourly cron resuming PAUSED roadmaps whose planned pause_end_date has elapsed in learner local TZ (UC-22)."""
    factory = session_factory or async_session_factory
    effective_now = now or datetime.now(UTC)

    async with factory() as read_session:
        active_pauses = await create_pause_record_port(read_session).list_active_pauses()

    resumed_count = 0
    for pause in active_pauses:
        async with factory() as item_session:
            try:
                roadmap_repo = get_roadmap_repository(item_session)
                roadmap = await roadmap_repo.get_by_id(pause.roadmap_id)
                if roadmap is None or roadmap.status != RoadmapStatus.PAUSED:
                    continue

                user_query_port = get_planning_user_query_port(item_session)
                user_snap = await user_query_port.get_user_by_id(roadmap.user_id)
                user_tz = (
                    user_snap.timezone
                    if (user_snap is not None and user_snap.timezone)
                    else "Asia/Ho_Chi_Minh"
                )
                learner_local_today = _resolve_learner_local_date(effective_now, user_tz)
                if learner_local_today <= pause.pause_end_date:
                    continue

                resume_uc = get_resume_roadmap_use_case(
                    goal_repo=get_goal_repository(item_session),
                    roadmap_repo=roadmap_repo,
                    schedule_repo=get_official_schedule_repository(item_session),
                    uow=get_planning_uow(item_session),
                    execution_sync_port=get_planning_execution_sync_port(item_session),
                    block_repo=get_schedule_block_repository(item_session),
                    user_query_port=user_query_port,
                    schedule_change_log_port=get_planning_schedule_change_log_port(item_session),
                    pause_record_port=get_planning_pause_record_port(item_session),
                    availability_query_port=get_planning_availability_query_port(item_session),
                    calendar_connection_query_port=get_planning_calendar_connection_query_port(
                        item_session
                    ),
                    domino_shift_engine=get_planning_domino_shift_engine(),
                )
                await resume_uc.execute_with_summary(
                    user_id=roadmap.user_id,
                    roadmap_id=roadmap.id,
                    confirm_soft_overflow=False,
                    now=effective_now,
                )
                resumed_count += 1
            except (
                ActiveRoadmapLimitExceededError,
                SoftOverflowConfirmationRequiredError,
                ProposalValidationGateError,
                InvalidRoadmapStateTransitionError,
            ) as exc:
                await item_session.rollback()
                logger.warning(
                    "auto_resume_skipped_for_roadmap roadmap_id=%s code=%s detail=%s",
                    pause.roadmap_id,
                    exc.code,
                    exc.message,
                )
            except Exception:
                await item_session.rollback()
                logger.exception(
                    "auto_resume_unexpected_error roadmap_id=%s",
                    pause.roadmap_id,
                )
    return resumed_count


@broker.task(schedule=[{"cron": "* * * * *"}])
async def poll_planning_outbox_events(batch_size: int = 50) -> int:
    """Poll unprocessed Planning outbox events (`AvailabilityUpdatedEvent`, `WeeklyReviewCompleted`, `UserDowngradedToFreeEvent`) idempotently."""
    from src.planning.application.use_cases import (
        HandleAccountDeletedEventUseCase,
        HandleAvailabilityUpdatedEventUseCase,
        HandleMilestoneProofGradedEventUseCase,
        HandleMilestoneProofOpenedEventUseCase,
        HandleUserDowngradedToFreeEventUseCase,
        HandleWeeklyReviewCompletedEventUseCase,
    )

    processed = 0
    async with async_session_factory() as session:
        outbox_repo = SqlAlchemyOutboxRepository(session)
        availability_events = await outbox_repo.list_unprocessed_events(
            event_type="AvailabilityUpdatedEvent",
            consumer_name=HandleAvailabilityUpdatedEventUseCase.CONSUMER_NAME,
            limit=batch_size,
        )
        if availability_events:
            uc = get_handle_availability_updated_event_use_case(
                roadmap_repo=get_roadmap_repository(session),
                milestone_repo=get_milestone_repository(session),
                proposal_repo=get_schedule_proposal_repository(session),
                availability_query_port=get_planning_availability_query_port(session),
                outbox_repo=outbox_repo,
                uow=get_planning_uow(session),
                goal_repo=get_goal_repository(session),
                execution_sync_port=get_planning_execution_sync_port(session),
                block_repo=get_schedule_block_repository(session),
                user_query_port=get_planning_user_query_port(session),
                calendar_connection_query_port=get_planning_calendar_connection_query_port(session),
            )
            event_rows = [
                (
                    ev.id,
                    (ev.payload or {}).get("user_id"),
                    _parse_iso_datetime((ev.payload or {}).get("occurred_at")),
                )
                for ev in availability_events
                if (ev.payload or {}).get("user_id")
            ]
            for event_id, raw_uid, occurred_at in event_rows:
                await uc.execute(
                    event_id=event_id,
                    user_id=UUID(str(raw_uid)),
                    occurred_at=occurred_at,
                )
                processed += 1

        weekly_review_events = await outbox_repo.list_unprocessed_events(
            event_type=HandleWeeklyReviewCompletedEventUseCase.EVENT_TYPE,
            consumer_name=HandleWeeklyReviewCompletedEventUseCase.CONSUMER_NAME,
            limit=batch_size,
        )
        if weekly_review_events:
            review_uc = get_handle_weekly_review_completed_event_use_case(
                roadmap_repo=get_roadmap_repository(session),
                outbox_repo=outbox_repo,
                uow=get_planning_uow(session),
            )
            for ev in weekly_review_events:
                payload = ev.payload or {}
                raw_uid = payload.get("user_id")
                if not raw_uid:
                    continue
                raw_rid = payload.get("roadmap_id")
                cleaned_rid = str(raw_rid).strip() if raw_rid is not None else ""
                await review_uc.execute(
                    event_id=ev.id,
                    user_id=UUID(str(raw_uid)),
                    roadmap_id=UUID(cleaned_rid) if cleaned_rid else None,
                )
                processed += 1

        opened_events = await outbox_repo.list_unprocessed_events(
            event_type=HandleMilestoneProofOpenedEventUseCase.EVENT_TYPE,
            consumer_name=HandleMilestoneProofOpenedEventUseCase.CONSUMER_NAME,
            limit=batch_size,
        )
        if opened_events:
            opened_uc = get_handle_milestone_proof_opened_event_use_case(
                milestone_repo=get_milestone_repository(session),
                roadmap_repo=get_roadmap_repository(session),
                outbox_repo=outbox_repo,
                uow=get_planning_uow(session),
            )
            for ev in opened_events:
                payload = ev.payload or {}
                raw_uid, raw_mid = payload.get("user_id"), payload.get("milestone_id")
                opened_at = _parse_iso_datetime(payload.get("opened_at"))
                if not raw_uid or not raw_mid or opened_at is None:
                    continue
                await opened_uc.execute(
                    event_id=ev.id,
                    user_id=UUID(str(raw_uid)),
                    milestone_id=UUID(str(raw_mid)),
                    opened_at=opened_at,
                )
                processed += 1

        proof_events = await outbox_repo.list_unprocessed_events(
            event_type=HandleMilestoneProofGradedEventUseCase.EVENT_TYPE,
            consumer_name=HandleMilestoneProofGradedEventUseCase.CONSUMER_NAME,
            limit=batch_size,
        )
        if proof_events:
            proof_uc = get_handle_milestone_proof_graded_event_use_case(
                milestone_repo=get_milestone_repository(session),
                roadmap_repo=get_roadmap_repository(session),
                outbox_repo=outbox_repo,
                uow=get_planning_uow(session),
            )
            for ev in proof_events:
                payload = ev.payload or {}
                raw_uid, raw_mid = payload.get("user_id"), payload.get("milestone_id")
                if not raw_uid or not raw_mid:
                    continue
                await proof_uc.execute(
                    event_id=ev.id,
                    user_id=UUID(str(raw_uid)),
                    milestone_id=UUID(str(raw_mid)),
                    passed=bool(payload.get("passed")),
                )
                processed += 1

        downgrade_events = await outbox_repo.list_unprocessed_events(
            event_type=HandleUserDowngradedToFreeEventUseCase.EVENT_TYPE,
            consumer_name=HandleUserDowngradedToFreeEventUseCase.CONSUMER_NAME,
            limit=batch_size,
        )
        if downgrade_events:
            downgrade_uc = get_handle_user_downgraded_to_free_event_use_case(
                roadmap_repo=get_roadmap_repository(session),
                outbox_repo=outbox_repo,
                uow=get_planning_uow(session),
                schedule_change_log_port=get_planning_schedule_change_log_port(session),
                schedule_repo=get_official_schedule_repository(session),
            )
            for ev in downgrade_events:
                payload = ev.payload or {}
                raw_uid = payload.get("user_id")
                if not raw_uid:
                    continue
                raw_max = payload.get("max_active_roadmaps", 3)
                try:
                    max_active = int(raw_max)
                except (TypeError, ValueError):
                    max_active = 3
                await downgrade_uc.execute(
                    event_id=ev.id,
                    user_id=UUID(str(raw_uid)),
                    max_active_roadmaps=max_active,
                    expired_at=_parse_iso_datetime(payload.get("expired_at")),
                )
                processed += 1

        deleted_events = await outbox_repo.list_unprocessed_events(
            event_type=HandleAccountDeletedEventUseCase.EVENT_TYPE,
            consumer_name=HandleAccountDeletedEventUseCase.CONSUMER_NAME,
            limit=batch_size,
        )
        if deleted_events:
            from sqlalchemy import delete as sa_delete
            from sqlalchemy import select as sa_select
            from sqlalchemy import update as sa_update

            from src.planning.infrastructure.orm.knowledge_orm import KnowledgeSourceORM
            from src.planning.infrastructure.orm.planning_orm import GoalORM, ScheduleProposalORM
            from src.shared_kernel.infrastructure.workflow.retention import (
                scrub_clarification_mapping,
                scrub_workflow_data_for_user,
            )

            async def _purge_knowledge_sources(uid: UUID) -> int:
                result = await session.execute(
                    sa_delete(KnowledgeSourceORM).where(KnowledgeSourceORM.user_id == uid)
                )
                return int(getattr(result, "rowcount", 0) or 0)

            async def _scrub_proposals_and_goals(uid: UUID) -> int:
                await session.execute(
                    sa_update(GoalORM)
                    .where(GoalORM.user_id == uid)
                    .values(raw_description="", clarification_context=None)
                )
                proposals = list(
                    (
                        await session.execute(
                            sa_select(ScheduleProposalORM).where(ScheduleProposalORM.user_id == uid)
                        )
                    )
                    .scalars()
                    .all()
                )
                scrubbed = 0
                for prop in proposals:
                    changed = False
                    if isinstance(prop.proposal_data, dict):
                        cleaned, c1 = scrub_clarification_mapping(prop.proposal_data)
                        if c1:
                            prop.proposal_data = cleaned
                            changed = True
                    if isinstance(prop.original_proposal_data, dict):
                        cleaned_orig, c2 = scrub_clarification_mapping(prop.original_proposal_data)
                        if c2:
                            prop.original_proposal_data = cleaned_orig
                            changed = True
                    if changed:
                        scrubbed += 1
                return scrubbed

            async def _scrub_workflows(uid: UUID) -> int:
                return await scrub_workflow_data_for_user(session, uid)

            deleted_uc = HandleAccountDeletedEventUseCase(
                goal_repo=get_goal_repository(session),
                roadmap_repo=get_roadmap_repository(session),
                outbox_repo=outbox_repo,
                uow=get_planning_uow(session),
                purge_knowledge_sources=_purge_knowledge_sources,
                scrub_proposals_and_goals=_scrub_proposals_and_goals,
                scrub_workflows=_scrub_workflows,
            )
            for ev in deleted_events:
                raw_uid = (ev.payload or {}).get("user_id")
                if not raw_uid:
                    continue
                await deleted_uc.execute(event_id=ev.id, user_id=UUID(str(raw_uid)))
                processed += 1
    return processed


async def _handle_availability_updated_outbox_event(
    event_id: UUID, payload: dict[str, Any]
) -> None:
    user_id = payload.get("user_id")
    if not user_id:
        return
    await consume_availability_updated_event.kiq(
        event_id=str(event_id),
        user_id=str(user_id),
        availability_mode=str(payload.get("availability_mode", "")),
        occurred_at=str(payload.get("occurred_at") or "") or None,
    )


async def _handle_weekly_review_completed_outbox_event(
    event_id: UUID, payload: dict[str, Any]
) -> None:
    user_id = payload.get("user_id")
    if not user_id:
        return
    raw_roadmap_id = payload.get("roadmap_id")
    cleaned_rid = str(raw_roadmap_id).strip() if raw_roadmap_id is not None else ""
    await consume_weekly_review_completed_event.kiq(
        event_id=str(event_id),
        user_id=str(user_id),
        roadmap_id=cleaned_rid or None,
    )


async def _handle_milestone_proof_graded_outbox_event(
    event_id: UUID, payload: dict[str, Any]
) -> None:
    user_id, milestone_id = payload.get("user_id"), payload.get("milestone_id")
    if not user_id or not milestone_id:
        return
    await consume_milestone_proof_graded_event.kiq(
        event_id=str(event_id),
        user_id=str(user_id),
        milestone_id=str(milestone_id),
        passed=bool(payload.get("passed")),
    )


async def _handle_milestone_proof_opened_outbox_event(
    event_id: UUID, payload: dict[str, Any]
) -> None:
    user_id, milestone_id = payload.get("user_id"), payload.get("milestone_id")
    if not user_id or not milestone_id:
        return
    await consume_milestone_proof_opened_event.kiq(
        event_id=str(event_id),
        user_id=str(user_id),
        milestone_id=str(milestone_id),
        opened_at=str(payload.get("opened_at") or ""),
    )


async def _handle_user_downgraded_outbox_event(event_id: UUID, payload: dict[str, Any]) -> None:
    user_id = payload.get("user_id")
    if not user_id:
        return
    raw_max = payload.get("max_active_roadmaps", 3)
    try:
        max_active = int(raw_max)
    except (TypeError, ValueError):
        max_active = 3
    raw_expired_at = payload.get("expired_at")
    cleaned_expired_at = str(raw_expired_at).strip() if raw_expired_at is not None else ""
    await consume_user_downgraded_to_free_event.kiq(
        event_id=str(event_id),
        user_id=str(user_id),
        max_active_roadmaps=max_active,
        expired_at=cleaned_expired_at or None,
    )


register_outbox_handler(
    "AvailabilityUpdatedEvent",
    "planning.availability_updated_dispatch",
    _handle_availability_updated_outbox_event,
)
register_outbox_handler(
    "WeeklyReviewCompleted",
    "planning.weekly_review_completed_dispatch",
    _handle_weekly_review_completed_outbox_event,
)
register_outbox_handler(
    "MilestoneProofGraded",
    "planning.milestone_proof_graded_dispatch",
    _handle_milestone_proof_graded_outbox_event,
)
register_outbox_handler(
    "MilestoneProofOpened",
    "planning.milestone_proof_opened_dispatch",
    _handle_milestone_proof_opened_outbox_event,
)
register_outbox_handler(
    "UserDowngradedToFreeEvent",
    "planning.user_downgraded_dispatch",
    _handle_user_downgraded_outbox_event,
)


@broker.task(schedule=[{"cron": "35 2 * * *"}])
async def sweep_expired_planning_clarifications(
    *,
    session_factory: Any = None,
    now: datetime | None = None,
    batch_size: int = 200,
) -> dict[str, int]:
    """Daily PDPL sweeper: scrub raw clarification text older than retention TTL."""
    from datetime import timedelta

    from sqlalchemy import select

    from src.planning.infrastructure.orm.planning_orm import GoalORM, ScheduleProposalORM
    from src.shared_kernel.config import get_settings
    from src.shared_kernel.infrastructure.workflow.retention import scrub_clarification_mapping

    settings = get_settings()
    effective_now = now or datetime.now(UTC)
    if effective_now.tzinfo is None:
        effective_now = effective_now.replace(tzinfo=UTC)
    cutoff = effective_now - timedelta(days=settings.retention_clarification_days)

    goals_scrubbed = 0
    proposals_scrubbed = 0
    session_maker = session_factory or async_session_factory
    async with session_maker() as session:
        async with session.begin():
            goals = list(
                (
                    await session.execute(
                        select(GoalORM)
                        .where(
                            GoalORM.created_at < cutoff,
                            GoalORM.clarification_context.is_not(None),
                        )
                        .order_by(GoalORM.created_at.asc())
                        .limit(max(1, min(batch_size, 1000)))
                    )
                )
                .scalars()
                .all()
            )
            for goal in goals:
                goal.clarification_context = None
                goals_scrubbed += 1

            proposals = list(
                (
                    await session.execute(
                        select(ScheduleProposalORM)
                        .where(ScheduleProposalORM.created_at < cutoff)
                        .order_by(ScheduleProposalORM.created_at.asc())
                        .limit(max(1, min(batch_size, 1000)))
                    )
                )
                .scalars()
                .all()
            )
            for prop in proposals:
                changed = False
                if isinstance(prop.proposal_data, dict):
                    cleaned, c1 = scrub_clarification_mapping(prop.proposal_data)
                    if c1:
                        prop.proposal_data = cleaned
                        changed = True
                if isinstance(prop.original_proposal_data, dict):
                    cleaned_orig, c2 = scrub_clarification_mapping(prop.original_proposal_data)
                    if c2:
                        prop.original_proposal_data = cleaned_orig
                        changed = True
                if changed:
                    proposals_scrubbed += 1

    return {
        "goals_clarifications_scrubbed": goals_scrubbed,
        "proposals_clarifications_scrubbed": proposals_scrubbed,
    }
