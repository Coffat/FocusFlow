"""Evaluation bounded context Taskiq tasks.

Kept as an importable worker/scheduler module referenced by supervisord.conf.
Overdue task sweeping is owned exclusively by `src.execution.presentation.tasks`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

import structlog

from src.account.public_api import create_learner_memory_query_port
from src.evaluation.application.dtos.quality_telemetry import AdminAIQualityTelemetryReportDTO
from src.evaluation.application.use_cases.quality_telemetry import (
    ComputeAdminAIQualityTelemetryUseCase,
)
from src.evaluation.infrastructure.repositories.quality_telemetry_repository import (
    SqlAlchemyEvaluationQualityTelemetryRepository,
)
from src.evaluation.presentation.deps import build_scheduled_periodic_reviews_use_case
from src.execution.public_api import create_execution_quality_telemetry_port
from src.planning.public_api import create_planning_quality_telemetry_port
from src.shared_kernel.infrastructure.database.session import async_session_factory
from src.shared_kernel.infrastructure.worker.broker import broker

logger = structlog.get_logger("focusflow.evaluation.tasks")

_DAILY_TELEMETRY_WINDOWS: tuple[int, ...] = (7, 30)


def _serialize_aggregate_snapshot(report: AdminAIQualityTelemetryReportDTO) -> dict[str, Any]:
    """Serialize strictly aggregate telemetry fields with zero PII (no user_id, email, or roadmap_id)."""
    return {
        "scope": report.scope,
        "window_days": report.window_days,
        "generated_at": report.generated_at.isoformat(),
        "active_users_count": report.active_users_count,
        "total_roadmaps_count": report.total_roadmaps_count,
        "apply_rate": report.apply_rate,
        "total_proposals": report.total_proposals,
        "applied_proposals": report.applied_proposals,
        "discarded_proposals": report.discarded_proposals,
        "proposal_edit_rate": report.proposal_edit_rate,
        "avg_proposal_edits": report.avg_proposal_edits,
        "task_cancel_rate": report.task_cancel_rate,
        "task_manual_edit_rate": report.task_manual_edit_rate,
        "task_completion_rate": report.task_completion_rate,
        "session_completion_rate": report.session_completion_rate,
        "session_early_stop_rate": report.session_early_stop_rate,
        "mean_actual_to_planned_ratio": report.mean_actual_to_planned_ratio,
        "mastery_delta": report.mastery_delta,
        "milestones_with_repeat_proofs": report.milestones_with_repeat_proofs,
        "mean_concept_mastery": report.mean_concept_mastery,
        "mean_calibration_error": report.mean_calibration_error,
        "illusion_of_competence_rate": report.illusion_of_competence_rate,
        "proof_attempts_count": report.proof_attempts_count,
        "concept_masteries_count": report.concept_masteries_count,
        "insufficient_data_signals": list(report.insufficient_data_signals),
    }


@broker.task(schedule=[{"cron": "15 0 * * *"}])
async def emit_daily_ai_quality_telemetry_snapshot(
    *,
    session_factory: Any = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Emit daily system-wide AI quality telemetry snapshots (7d & 30d) as structured JSON logs (UC-28).

    Logs strictly aggregate counts and ratios — never emits PII, emails, or user/roadmap identifiers.
    """
    session_maker = session_factory or async_session_factory
    snapshots: dict[int, dict[str, Any]] = {}

    async with session_maker() as session:
        use_case = ComputeAdminAIQualityTelemetryUseCase(
            planning_telemetry_port=create_planning_quality_telemetry_port(session),
            execution_telemetry_port=create_execution_quality_telemetry_port(session),
            evaluation_telemetry_repo=SqlAlchemyEvaluationQualityTelemetryRepository(session),
            learner_memory_port=create_learner_memory_query_port(session),
        )
        for window_days in _DAILY_TELEMETRY_WINDOWS:
            report = await use_case.execute(
                actor_role="ADMIN",
                window_days=window_days,
                now=now,
            )
            payload = _serialize_aggregate_snapshot(report)
            snapshots[window_days] = payload
            logger.info("ai_quality_telemetry_daily_snapshot", **payload)

    return {"windows": snapshots}


async def _run_scheduled_periodic_reviews(
    *,
    cycle: Literal["WEEKLY", "MONTHLY"],
    session_factory: Any = None,
    now: datetime | None = None,
    llm_provider: Any = None,
    quota_port: Any = None,
) -> dict[str, Any]:
    session_maker = session_factory or async_session_factory
    async with session_maker() as session:
        use_case = await build_scheduled_periodic_reviews_use_case(
            session,
            session_factory=session_maker,
            llm_provider=llm_provider,
            quota_port=quota_port,
        )
        result = await use_case.execute(cycle=cycle, now=now)
        payload = result.to_dict()
        logger.info("scheduled_periodic_reviews_completed", **payload)
        return payload


# Hourly at :15 UTC so every IANA timezone enters Monday 01:00+ promptly.
@broker.task(schedule=[{"cron": "15 * * * *"}])
async def run_scheduled_weekly_reviews(
    *,
    session_factory: Any = None,
    now: datetime | None = None,
    llm_provider: Any = None,
    quota_port: Any = None,
) -> dict[str, Any]:
    """Automatically generate Weekly SRL Reviews for eligible active roadmaps (quota-enforced)."""
    return await _run_scheduled_periodic_reviews(
        cycle="WEEKLY",
        session_factory=session_factory,
        now=now,
        llm_provider=llm_provider,
        quota_port=quota_port,
    )


# Hourly at :35 UTC so every IANA timezone enters day 1 01:00+ promptly.
@broker.task(schedule=[{"cron": "35 * * * *"}])
async def run_scheduled_monthly_reviews(
    *,
    session_factory: Any = None,
    now: datetime | None = None,
    llm_provider: Any = None,
    quota_port: Any = None,
) -> dict[str, Any]:
    """Automatically generate Monthly SRL Reviews for eligible active roadmaps (quota-enforced)."""
    return await _run_scheduled_periodic_reviews(
        cycle="MONTHLY",
        session_factory=session_factory,
        now=now,
        llm_provider=llm_provider,
        quota_port=quota_port,
    )


@broker.task(schedule=[{"cron": "* * * * *"}])
async def poll_evaluation_outbox_events(batch_size: int = 50) -> int:
    """Fallback poller for Evaluation outbox consumers (idempotent via processed_events)."""
    from uuid import UUID

    from sqlalchemy import delete

    from src.evaluation.application.use_cases.account_deleted_consumer import (
        HandleAccountDeletedEvaluationUseCase,
    )
    from src.evaluation.infrastructure.orm.ai_review_orm import AIReviewORM
    from src.evaluation.infrastructure.orm.milestone_proof_orm import MilestoneProofORM
    from src.evaluation.infrastructure.orm.pause_record_orm import PauseRecordORM
    from src.planning.public_api import create_planning_execution_bridge
    from src.shared_kernel.infrastructure.database.sqlalchemy_uow import SqlAlchemyUnitOfWork
    from src.shared_kernel.infrastructure.outbox.repository import SqlAlchemyOutboxRepository

    processed = 0
    async with async_session_factory() as session:
        outbox_repo = SqlAlchemyOutboxRepository(session)
        deleted_events = await outbox_repo.list_unprocessed_events(
            event_type=HandleAccountDeletedEvaluationUseCase.EVENT_TYPE,
            consumer_name=HandleAccountDeletedEvaluationUseCase.CONSUMER_NAME,
            limit=batch_size,
        )
        if deleted_events:
            planning_bridge = create_planning_execution_bridge(session)

            async def _purge_user_evaluation_data(uid: UUID) -> int:
                total = 0
                rev_res = await session.execute(
                    delete(AIReviewORM).where(AIReviewORM.user_id == uid)
                )
                total += int(getattr(rev_res, "rowcount", 0) or 0)
                proof_res = await session.execute(
                    delete(MilestoneProofORM).where(MilestoneProofORM.user_id == uid)
                )
                total += int(getattr(proof_res, "rowcount", 0) or 0)
                # Fetch roadmap IDs via planning.public_api (no cross-context JOIN).
                roadmaps = await planning_bridge.get_user_roadmaps_context(uid)
                roadmap_ids = [rm.roadmap_id for rm in roadmaps]
                if roadmap_ids:
                    pause_res = await session.execute(
                        delete(PauseRecordORM).where(PauseRecordORM.roadmap_id.in_(roadmap_ids))
                    )
                    total += int(getattr(pause_res, "rowcount", 0) or 0)
                await session.flush()
                return total

            deleted_uc = HandleAccountDeletedEvaluationUseCase(
                outbox_repo=outbox_repo,
                uow=SqlAlchemyUnitOfWork(session),
                purge_user_evaluation_data=_purge_user_evaluation_data,
            )
            for ev in deleted_events:
                raw_uid = (ev.payload or {}).get("user_id")
                if not raw_uid:
                    continue
                await deleted_uc.execute(event_id=ev.id, user_id=UUID(str(raw_uid)))
                processed += 1
    return processed
