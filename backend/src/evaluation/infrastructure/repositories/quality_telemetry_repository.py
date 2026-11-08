from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.evaluation.application.dtos.quality_telemetry import (
    EvaluationQualitySignalsDTO,
    ProofAttemptSampleDTO,
)
from src.evaluation.application.ports.quality_telemetry_repository_port import (
    EvaluationQualityTelemetryRepositoryPort,
)
from src.evaluation.infrastructure.orm.milestone_proof_orm import MilestoneProofORM
from src.evaluation.infrastructure.orm.schedule_change_log_orm import ScheduleChangeLogORM
from src.planning.public_api import create_planning_execution_bridge


class SqlAlchemyEvaluationQualityTelemetryRepository(EvaluationQualityTelemetryRepositoryPort):
    """Read-only SQLAlchemy repository for `schedule_change_logs` and `milestone_proofs` telemetry.

    Avoids cross-context SQL JOINs by accepting verified `roadmap_ids` from Planning's query port.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_evaluation_quality_signals(
        self,
        *,
        user_id: UUID,
        roadmap_ids: Sequence[UUID],
        roadmap_id: UUID | None = None,
        since: datetime | None = None,
    ) -> EvaluationQualitySignalsDTO:
        owned_ids = list(dict.fromkeys(roadmap_ids))

        # IDOR protection: when a specific roadmap_id was requested, strictly intersect with
        # verified owned_ids so mismatched/unowned roadmap_ids return empty telemetry.
        if roadmap_id is not None:
            owned_ids = [rid for rid in owned_ids if rid == roadmap_id]
            if not owned_ids:
                return EvaluationQualitySignalsDTO()

        manual_edit_events = 0
        unique_manually_edited_tasks = 0
        if owned_ids:
            log_conditions = [
                ScheduleChangeLogORM.roadmap_id.in_(owned_ids),
                ScheduleChangeLogORM.trigger_type == "MANUAL_EDIT",
            ]
            if since is not None:
                log_conditions.append(ScheduleChangeLogORM.created_at >= since)
            log_stmt = select(
                func.count(ScheduleChangeLogORM.id),
                func.count(func.distinct(ScheduleChangeLogORM.task_id)),
            ).where(*log_conditions)
            log_row = (await self._session.execute(log_stmt)).one()
            manual_edit_events = int(log_row[0] or 0)
            unique_manually_edited_tasks = int(log_row[1] or 0)

        proof_conditions = [
            MilestoneProofORM.user_id == user_id,
            MilestoneProofORM.score.is_not(None),
            MilestoneProofORM.submitted_at.is_not(None),
        ]
        if since is not None:
            proof_conditions.append(MilestoneProofORM.submitted_at >= since)

        if roadmap_id is not None:
            milestones = await create_planning_execution_bridge(
                self._session
            ).get_milestones_context(owned_ids)
            if not milestones:
                return EvaluationQualitySignalsDTO(
                    manual_edit_events=manual_edit_events,
                    unique_manually_edited_tasks=unique_manually_edited_tasks,
                    proof_attempts=(),
                )
            proof_conditions.append(MilestoneProofORM.milestone_id.in_(list(milestones.keys())))

        proof_stmt = (
            select(
                MilestoneProofORM.milestone_id,
                MilestoneProofORM.score,
                MilestoneProofORM.confidence,
                MilestoneProofORM.submitted_at,
                MilestoneProofORM.user_id,
            )
            .where(*proof_conditions)
            .order_by(
                MilestoneProofORM.submitted_at.asc(),
                MilestoneProofORM.created_at.asc(),
                MilestoneProofORM.id.asc(),
            )
        )
        proof_rows = (await self._session.execute(proof_stmt)).all()
        proof_attempts = tuple(
            ProofAttemptSampleDTO(
                milestone_id=row[0],
                score=int(row[1]),
                confidence=float(row[2]) if row[2] is not None else None,
                submitted_at=row[3],
                user_id=row[4],
            )
            for row in proof_rows
            if row[1] is not None and row[3] is not None
        )

        return EvaluationQualitySignalsDTO(
            manual_edit_events=manual_edit_events,
            unique_manually_edited_tasks=unique_manually_edited_tasks,
            proof_attempts=proof_attempts,
        )

    async def get_system_evaluation_quality_signals(
        self,
        *,
        user_id: UUID | None = None,
        roadmap_id: UUID | None = None,
        roadmap_ids: Sequence[UUID] = (),
        since: datetime | None = None,
    ) -> EvaluationQualitySignalsDTO:
        """Read-only system-wide (or user/roadmap-scoped) telemetry for Admin Portal (UC-28).

        Queries only Evaluation-owned `schedule_change_logs` and `milestone_proofs` (no cross-context JOINs).
        """
        if user_id is not None:
            return await self.get_evaluation_quality_signals(
                user_id=user_id,
                roadmap_ids=roadmap_ids,
                roadmap_id=roadmap_id,
                since=since,
            )

        scoped_roadmap_ids = list(dict.fromkeys(roadmap_ids))
        if roadmap_id is not None:
            scoped_roadmap_ids = [roadmap_id]

        log_conditions: list[ColumnElement[bool]] = [
            ScheduleChangeLogORM.trigger_type == "MANUAL_EDIT"
        ]
        if scoped_roadmap_ids:
            log_conditions.append(ScheduleChangeLogORM.roadmap_id.in_(scoped_roadmap_ids))
        if since is not None:
            log_conditions.append(ScheduleChangeLogORM.created_at >= since)

        log_stmt = select(
            func.count(ScheduleChangeLogORM.id),
            func.count(func.distinct(ScheduleChangeLogORM.task_id)),
        ).where(*log_conditions)
        log_row = (await self._session.execute(log_stmt)).one()
        manual_edit_events = int(log_row[0] or 0)
        unique_manually_edited_tasks = int(log_row[1] or 0)

        proof_conditions: list[ColumnElement[bool]] = [
            MilestoneProofORM.score.is_not(None),
            MilestoneProofORM.submitted_at.is_not(None),
        ]
        if since is not None:
            proof_conditions.append(MilestoneProofORM.submitted_at >= since)

        if roadmap_id is not None:
            milestones = await create_planning_execution_bridge(
                self._session
            ).get_milestones_context([roadmap_id])
            if not milestones:
                return EvaluationQualitySignalsDTO(
                    manual_edit_events=manual_edit_events,
                    unique_manually_edited_tasks=unique_manually_edited_tasks,
                    proof_attempts=(),
                )
            proof_conditions.append(MilestoneProofORM.milestone_id.in_(list(milestones.keys())))

        proof_stmt = (
            select(
                MilestoneProofORM.milestone_id,
                MilestoneProofORM.score,
                MilestoneProofORM.confidence,
                MilestoneProofORM.submitted_at,
                MilestoneProofORM.user_id,
            )
            .where(*proof_conditions)
            .order_by(
                MilestoneProofORM.submitted_at.asc(),
                MilestoneProofORM.created_at.asc(),
                MilestoneProofORM.id.asc(),
            )
        )
        proof_rows = (await self._session.execute(proof_stmt)).all()
        proof_attempts = tuple(
            ProofAttemptSampleDTO(
                milestone_id=row[0],
                score=int(row[1]),
                confidence=float(row[2]) if row[2] is not None else None,
                submitted_at=row[3],
                user_id=row[4],
            )
            for row in proof_rows
            if row[1] is not None and row[3] is not None
        )

        return EvaluationQualitySignalsDTO(
            manual_edit_events=manual_edit_events,
            unique_manually_edited_tasks=unique_manually_edited_tasks,
            proof_attempts=proof_attempts,
        )
