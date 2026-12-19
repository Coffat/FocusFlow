from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal
from uuid import UUID

from src.account.public_api import AICallSummarySnapshotDTO


@dataclass(frozen=True, slots=True)
class ProofAttemptSampleDTO:
    """Single graded MilestoneProof submission sample used for mastery & calibration telemetry."""

    milestone_id: UUID
    score: int
    confidence: float | None
    submitted_at: datetime
    user_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class EvaluationQualitySignalsDTO:
    """Raw evaluation-context telemetry facts from `schedule_change_logs` and `milestone_proofs`."""

    manual_edit_events: int = 0
    unique_manually_edited_tasks: int = 0
    proof_attempts: tuple[ProofAttemptSampleDTO, ...] = ()


@dataclass(frozen=True, slots=True)
class UserSignalQualityReportDTO:
    """Aggregated 4-signal learner-behavior quality report across all 4 Bounded Contexts."""

    user_id: UUID
    roadmap_id: UUID | None
    window_days: int | None

    # Signal 1 — Apply Rate
    apply_rate: float | None
    total_proposals: int
    applied_proposals: int
    discarded_proposals: int

    # Signal 2 — Proposal & Task Edit/Cancel Rate
    proposal_edit_rate: float | None
    avg_proposal_edits: float | None
    task_cancel_rate: float | None
    task_manual_edit_rate: float | None

    # Signal 3 — Completion & Adherence Rate
    task_completion_rate: float | None
    session_completion_rate: float | None
    session_early_stop_rate: float | None
    mean_actual_to_planned_ratio: float | None

    # Signal 4 — Mastery & Calibration
    mastery_delta: float | None
    milestones_with_repeat_proofs: int
    mean_concept_mastery: float | None
    mean_calibration_error: float | None
    illusion_of_competence_rate: float | None

    insufficient_data_signals: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class AdminAIQualityTelemetryReportDTO:
    """Aggregated system-wide or user-scoped AI quality telemetry report for Admin Portal (UC-28)."""

    scope: Literal["SYSTEM", "USER"]
    user_id: UUID | None
    roadmap_id: UUID | None
    window_days: int | None
    generated_at: datetime
    active_users_count: int
    total_roadmaps_count: int

    # Signal 1 — Apply Rate
    apply_rate: float | None
    total_proposals: int
    applied_proposals: int
    discarded_proposals: int

    # Signal 2 — Proposal & Task Edit/Cancel Rate
    proposal_edit_rate: float | None
    avg_proposal_edits: float | None
    task_cancel_rate: float | None
    task_manual_edit_rate: float | None

    # Signal 3 — Completion & Adherence Rate
    task_completion_rate: float | None
    session_completion_rate: float | None
    session_early_stop_rate: float | None
    mean_actual_to_planned_ratio: float | None

    # Signal 4 — Mastery & Calibration
    mastery_delta: float | None
    milestones_with_repeat_proofs: int
    mean_concept_mastery: float | None
    mean_calibration_error: float | None
    illusion_of_competence_rate: float | None
    proof_attempts_count: int
    concept_masteries_count: int

    insufficient_data_signals: tuple[str, ...]
    ai_call_summary: AICallSummarySnapshotDTO = field(default_factory=AICallSummarySnapshotDTO)
