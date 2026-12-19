from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal, Protocol
from uuid import UUID

from src.account.public_api import (
    AICallSummarySnapshotDTO,
    AIUsageQueryPort,
    ConceptMasterySnapshotDTO,
    LearnerMemoryQueryPort,
)
from src.evaluation.application.dtos.quality_telemetry import (
    AdminAIQualityTelemetryReportDTO,
    EvaluationQualitySignalsDTO,
    ProofAttemptSampleDTO,
    UserSignalQualityReportDTO,
)
from src.evaluation.application.ports.quality_telemetry_repository_port import (
    EvaluationQualityTelemetryRepositoryPort,
)
from src.execution.public_api import ExecutionQualitySignalsDTO, ExecutionQualityTelemetryPort
from src.planning.public_api import PlanningQualityTelemetryPort
from src.shared_kernel.domain.exceptions import DomainError

_ILLUSION_CONFIDENCE_THRESHOLD = 0.80
_ILLUSION_SCORE_THRESHOLD = 60


class AdminTelemetryForbiddenError(DomainError):
    """Raised when a non-ADMIN actor attempts to query Admin AI quality telemetry (UC-28)."""

    def __init__(
        self,
        message: str = "Chỉ quản trị viên (ADMIN) mới có quyền truy cập giám sát chất lượng AI.",
        code: str = "ADMIN_ROLE_REQUIRED",
    ) -> None:
        super().__init__(message=message, code=code)


class _ProposalSignalsLike(Protocol):
    @property
    def total_proposals(self) -> int: ...

    @property
    def applied_proposals(self) -> int: ...

    @property
    def discarded_proposals(self) -> int: ...

    @property
    def edited_proposals(self) -> int: ...

    @property
    def total_user_edits(self) -> int: ...


@dataclass(frozen=True, slots=True)
class _ComputedQualitySignals:
    apply_rate: float | None
    proposal_edit_rate: float | None
    avg_proposal_edits: float | None
    task_cancel_rate: float | None
    task_manual_edit_rate: float | None
    task_completion_rate: float | None
    session_completion_rate: float | None
    session_early_stop_rate: float | None
    mean_actual_to_planned_ratio: float | None
    mastery_delta: float | None
    milestones_with_repeat_proofs: int
    mean_concept_mastery: float | None
    mean_calibration_error: float | None
    illusion_of_competence_rate: float | None
    insufficient_data_signals: tuple[str, ...]


def _clamp_unit_interval(value: float) -> float:
    return max(0.0, min(1.0, value))


def _compute_quality_signals(
    *,
    proposal_signals: _ProposalSignalsLike,
    execution_signals: ExecutionQualitySignalsDTO,
    evaluation_signals: EvaluationQualitySignalsDTO,
    concept_masteries: Sequence[ConceptMasterySnapshotDTO],
) -> _ComputedQualitySignals:
    """Pure deterministic computation of the 4 real learner-behavior quality signal groups."""
    insufficient: list[str] = []

    # Signal 1 — Apply Rate
    decided_proposals = proposal_signals.applied_proposals + proposal_signals.discarded_proposals
    apply_rate: float | None
    if decided_proposals > 0:
        apply_rate = _clamp_unit_interval(proposal_signals.applied_proposals / decided_proposals)
    elif proposal_signals.total_proposals > 0:
        apply_rate = _clamp_unit_interval(
            proposal_signals.applied_proposals / proposal_signals.total_proposals
        )
    else:
        apply_rate = None
        insufficient.append("apply_rate")

    # Signal 2 — Proposal & Task Edit/Cancel Rate
    proposal_edit_rate: float | None
    avg_proposal_edits: float | None
    if proposal_signals.total_proposals > 0:
        proposal_edit_rate = _clamp_unit_interval(
            proposal_signals.edited_proposals / proposal_signals.total_proposals
        )
        avg_proposal_edits = proposal_signals.total_user_edits / proposal_signals.total_proposals
    else:
        proposal_edit_rate = None
        avg_proposal_edits = None
        insufficient.append("proposal_edit_rate")
        insufficient.append("avg_proposal_edits")

    task_cancel_rate: float | None
    task_manual_edit_rate: float | None
    if execution_signals.total_tasks > 0:
        task_cancel_rate = _clamp_unit_interval(
            execution_signals.cancelled_tasks / execution_signals.total_tasks
        )
        task_manual_edit_rate = _clamp_unit_interval(
            evaluation_signals.unique_manually_edited_tasks / execution_signals.total_tasks
        )
    else:
        task_cancel_rate = None
        task_manual_edit_rate = None
        insufficient.append("task_cancel_rate")
        insufficient.append("task_manual_edit_rate")

    # Signal 3 — Completion & Adherence Rate
    non_cancelled_tasks = max(0, execution_signals.total_tasks - execution_signals.cancelled_tasks)
    task_completion_rate: float | None
    if non_cancelled_tasks > 0:
        task_completion_rate = _clamp_unit_interval(
            execution_signals.completed_tasks / non_cancelled_tasks
        )
    else:
        task_completion_rate = None
        insufficient.append("task_completion_rate")

    finished_sessions = (
        execution_signals.completed_sessions
        + execution_signals.partial_sessions
        + execution_signals.cancelled_sessions
    )
    session_completion_rate: float | None
    session_early_stop_rate: float | None
    if finished_sessions > 0:
        session_completion_rate = _clamp_unit_interval(
            execution_signals.completed_sessions / finished_sessions
        )
        session_early_stop_rate = _clamp_unit_interval(
            (execution_signals.partial_sessions + execution_signals.cancelled_sessions)
            / finished_sessions
        )
    else:
        session_completion_rate = None
        session_early_stop_rate = None
        insufficient.append("session_completion_rate")
        insufficient.append("session_early_stop_rate")

    mean_actual_to_planned_ratio = execution_signals.mean_actual_to_planned_ratio
    if mean_actual_to_planned_ratio is None:
        insufficient.append("mean_actual_to_planned_ratio")

    # Signal 4 — Mastery & Calibration
    # Group by (user_id, milestone_id) so system-wide aggregation computes last - first accurately per learner-milestone.
    attempts_by_key: dict[tuple[UUID | None, UUID], list[ProofAttemptSampleDTO]] = defaultdict(list)
    for attempt in evaluation_signals.proof_attempts:
        attempts_by_key[(attempt.user_id, attempt.milestone_id)].append(attempt)

    deltas: list[float] = []
    for attempts in attempts_by_key.values():
        if len(attempts) < 2:
            continue
        ordered = sorted(attempts, key=lambda item: item.submitted_at)
        deltas.append(float(ordered[-1].score - ordered[0].score))

    milestones_with_repeat_proofs = len(deltas)
    mastery_delta: float | None
    if deltas:
        mastery_delta = sum(deltas) / len(deltas)
    else:
        mastery_delta = None
        insufficient.append("mastery_delta")

    mean_concept_mastery: float | None
    if concept_masteries:
        mean_concept_mastery = sum(float(item.mastery_score) for item in concept_masteries) / len(
            concept_masteries
        )
    else:
        mean_concept_mastery = None
        insufficient.append("mean_concept_mastery")

    calibrated_attempts = [
        attempt for attempt in evaluation_signals.proof_attempts if attempt.confidence is not None
    ]
    mean_calibration_error: float | None
    illusion_of_competence_rate: float | None
    if calibrated_attempts:
        mean_calibration_error = sum(
            abs(float(attempt.confidence) - (attempt.score / 100.0))
            for attempt in calibrated_attempts
            if attempt.confidence is not None
        ) / len(calibrated_attempts)
        illusion_count = sum(
            1
            for attempt in calibrated_attempts
            if attempt.confidence is not None
            and attempt.confidence >= _ILLUSION_CONFIDENCE_THRESHOLD
            and attempt.score < _ILLUSION_SCORE_THRESHOLD
        )
        illusion_of_competence_rate = _clamp_unit_interval(
            illusion_count / len(calibrated_attempts)
        )
    else:
        mean_calibration_error = None
        illusion_of_competence_rate = None
        insufficient.append("mean_calibration_error")
        insufficient.append("illusion_of_competence_rate")

    return _ComputedQualitySignals(
        apply_rate=apply_rate,
        proposal_edit_rate=proposal_edit_rate,
        avg_proposal_edits=avg_proposal_edits,
        task_cancel_rate=task_cancel_rate,
        task_manual_edit_rate=task_manual_edit_rate,
        task_completion_rate=task_completion_rate,
        session_completion_rate=session_completion_rate,
        session_early_stop_rate=session_early_stop_rate,
        mean_actual_to_planned_ratio=mean_actual_to_planned_ratio,
        mastery_delta=mastery_delta,
        milestones_with_repeat_proofs=milestones_with_repeat_proofs,
        mean_concept_mastery=mean_concept_mastery,
        mean_calibration_error=mean_calibration_error,
        illusion_of_competence_rate=illusion_of_competence_rate,
        insufficient_data_signals=tuple(insufficient),
    )


class ComputeUserSignalQualityTelemetryUseCase:
    """Compute the 4 real learner-behavior quality signals across Planning, Execution, Evaluation, and Account."""

    def __init__(
        self,
        *,
        planning_telemetry_port: PlanningQualityTelemetryPort,
        execution_telemetry_port: ExecutionQualityTelemetryPort,
        evaluation_telemetry_repo: EvaluationQualityTelemetryRepositoryPort,
        learner_memory_port: LearnerMemoryQueryPort,
        ai_usage_port: AIUsageQueryPort | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._planning_port = planning_telemetry_port
        self._execution_port = execution_telemetry_port
        self._evaluation_repo = evaluation_telemetry_repo
        self._learner_memory_port = learner_memory_port
        self._ai_usage_port = ai_usage_port
        self._clock: Callable[[], datetime] = clock or (lambda: datetime.now(UTC))

    async def execute(
        self,
        user_id: UUID,
        *,
        roadmap_id: UUID | None = None,
        window_days: int | None = None,
        now: datetime | None = None,
    ) -> UserSignalQualityReportDTO:
        if window_days is not None and window_days <= 0:
            raise ValueError("window_days must be a positive integer")

        since: datetime | None = None
        if window_days is not None:
            reference_now = now if now is not None else self._clock()
            since = reference_now - timedelta(days=window_days)

        proposal_signals = await self._planning_port.get_proposal_quality_signals(
            user_id,
            roadmap_id=roadmap_id,
            since=since,
        )
        execution_signals = await self._execution_port.get_execution_quality_signals(
            user_id,
            roadmap_id=roadmap_id,
            since=since,
        )
        evaluation_signals = await self._evaluation_repo.get_evaluation_quality_signals(
            user_id=user_id,
            roadmap_ids=proposal_signals.roadmap_ids,
            roadmap_id=roadmap_id,
            since=since,
        )

        # If caller scoped to a specific roadmap_id not owned by user_id, keep mastery empty as well.
        if roadmap_id is not None and not proposal_signals.roadmap_ids:
            concept_masteries = []
        else:
            concept_masteries = await self._learner_memory_port.list_concept_masteries(user_id)

        computed = _compute_quality_signals(
            proposal_signals=proposal_signals,
            execution_signals=execution_signals,
            evaluation_signals=evaluation_signals,
            concept_masteries=concept_masteries,
        )

        return UserSignalQualityReportDTO(
            user_id=user_id,
            roadmap_id=roadmap_id,
            window_days=window_days,
            apply_rate=computed.apply_rate,
            total_proposals=proposal_signals.total_proposals,
            applied_proposals=proposal_signals.applied_proposals,
            discarded_proposals=proposal_signals.discarded_proposals,
            proposal_edit_rate=computed.proposal_edit_rate,
            avg_proposal_edits=computed.avg_proposal_edits,
            task_cancel_rate=computed.task_cancel_rate,
            task_manual_edit_rate=computed.task_manual_edit_rate,
            task_completion_rate=computed.task_completion_rate,
            session_completion_rate=computed.session_completion_rate,
            session_early_stop_rate=computed.session_early_stop_rate,
            mean_actual_to_planned_ratio=computed.mean_actual_to_planned_ratio,
            mastery_delta=computed.mastery_delta,
            milestones_with_repeat_proofs=computed.milestones_with_repeat_proofs,
            mean_concept_mastery=computed.mean_concept_mastery,
            mean_calibration_error=computed.mean_calibration_error,
            illusion_of_competence_rate=computed.illusion_of_competence_rate,
            insufficient_data_signals=computed.insufficient_data_signals,
        )


class ComputeAdminAIQualityTelemetryUseCase:
    """Compute system-wide or user-scoped AI quality telemetry for Admin Portal & Daily Cron (UC-28)."""

    def __init__(
        self,
        *,
        planning_telemetry_port: PlanningQualityTelemetryPort,
        execution_telemetry_port: ExecutionQualityTelemetryPort,
        evaluation_telemetry_repo: EvaluationQualityTelemetryRepositoryPort,
        learner_memory_port: LearnerMemoryQueryPort,
        ai_usage_port: AIUsageQueryPort | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._planning_port = planning_telemetry_port
        self._execution_port = execution_telemetry_port
        self._evaluation_repo = evaluation_telemetry_repo
        self._learner_memory_port = learner_memory_port
        self._ai_usage_port = ai_usage_port
        self._clock: Callable[[], datetime] = clock or (lambda: datetime.now(UTC))

    async def execute(
        self,
        *,
        actor_role: str,
        window_days: int | None = 30,
        user_id: UUID | None = None,
        roadmap_id: UUID | None = None,
        now: datetime | None = None,
    ) -> AdminAIQualityTelemetryReportDTO:
        if actor_role.strip().upper() != "ADMIN":
            raise AdminTelemetryForbiddenError()
        if window_days is not None and window_days <= 0:
            raise ValueError("window_days must be a positive integer")

        reference_now = now if now is not None else self._clock()
        since: datetime | None = (
            reference_now - timedelta(days=window_days) if window_days is not None else None
        )

        proposal_signals = await self._planning_port.get_system_proposal_quality_signals(
            user_id=user_id,
            roadmap_id=roadmap_id,
            since=since,
        )
        execution_signals = await self._execution_port.get_system_execution_quality_signals(
            user_id=user_id,
            roadmap_id=roadmap_id,
            since=since,
        )
        evaluation_signals = await self._evaluation_repo.get_system_evaluation_quality_signals(
            user_id=user_id,
            roadmap_id=roadmap_id,
            roadmap_ids=proposal_signals.roadmap_ids,
            since=since,
        )

        if roadmap_id is not None and not proposal_signals.roadmap_ids:
            concept_masteries: list[ConceptMasterySnapshotDTO] = []
        else:
            concept_masteries = await self._learner_memory_port.list_system_concept_masteries(
                user_id=user_id,
                since=since,
            )

        computed = _compute_quality_signals(
            proposal_signals=proposal_signals,
            execution_signals=execution_signals,
            evaluation_signals=evaluation_signals,
            concept_masteries=concept_masteries,
        )
        ai_call_summary = (
            await self._ai_usage_port.get_ai_call_summary(
                user_id=user_id,
                roadmap_id=roadmap_id,
                since=since,
            )
            if self._ai_usage_port is not None
            else AICallSummarySnapshotDTO()
        )
        scope: Literal["SYSTEM", "USER"] = "USER" if user_id is not None else "SYSTEM"

        return AdminAIQualityTelemetryReportDTO(
            scope=scope,
            user_id=user_id,
            roadmap_id=roadmap_id,
            window_days=window_days,
            generated_at=reference_now,
            active_users_count=proposal_signals.active_users_count,
            total_roadmaps_count=proposal_signals.total_roadmaps_count,
            apply_rate=computed.apply_rate,
            total_proposals=proposal_signals.total_proposals,
            applied_proposals=proposal_signals.applied_proposals,
            discarded_proposals=proposal_signals.discarded_proposals,
            proposal_edit_rate=computed.proposal_edit_rate,
            avg_proposal_edits=computed.avg_proposal_edits,
            task_cancel_rate=computed.task_cancel_rate,
            task_manual_edit_rate=computed.task_manual_edit_rate,
            task_completion_rate=computed.task_completion_rate,
            session_completion_rate=computed.session_completion_rate,
            session_early_stop_rate=computed.session_early_stop_rate,
            mean_actual_to_planned_ratio=computed.mean_actual_to_planned_ratio,
            mastery_delta=computed.mastery_delta,
            milestones_with_repeat_proofs=computed.milestones_with_repeat_proofs,
            mean_concept_mastery=computed.mean_concept_mastery,
            mean_calibration_error=computed.mean_calibration_error,
            illusion_of_competence_rate=computed.illusion_of_competence_rate,
            proof_attempts_count=len(evaluation_signals.proof_attempts),
            concept_masteries_count=len(concept_masteries),
            insufficient_data_signals=computed.insufficient_data_signals,
            ai_call_summary=ai_call_summary,
        )
