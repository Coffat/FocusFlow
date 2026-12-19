"""Admin AI Quality Telemetry API Router (UC-28, ADR-008)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from src.account.public_api import UserSnapshotDTO
from src.evaluation.application.use_cases.quality_telemetry import (
    AdminTelemetryForbiddenError,
    ComputeAdminAIQualityTelemetryUseCase,
)
from src.evaluation.presentation.deps import (
    get_admin_ai_quality_telemetry_use_case,
    get_current_evaluation_admin_user,
)

router = APIRouter(
    prefix="/admin/telemetry",
    tags=["Admin AI Quality Telemetry (UC-28)"],
)


class AdminAICallSummaryResponse(BaseModel):
    """Aggregated AI call volume, token usage, and cost summary from `ai_usage_logs`."""

    total_calls: int = 0
    success_calls: int = 0
    failed_calls: int = 0
    timeout_calls: int = 0
    rate_limited_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    estimated_cost_usd: float = 0.0
    unpriced_calls: int = 0
    incomplete_cost_calls: int = 0
    cost_completeness_status: Literal["COMPLETE", "INCOMPLETE_LOWER_BOUND"] = "COMPLETE"


class AdminAIQualityTelemetryResponse(BaseModel):
    """Pydantic v2 response schema for Admin AI Quality Telemetry (UC-28)."""

    scope: Literal["SYSTEM", "USER"]
    user_id: UUID | None = None
    roadmap_id: UUID | None = None
    window_days: int | None = None
    generated_at: datetime
    active_users_count: int
    total_roadmaps_count: int

    # Signal 1 — Apply Rate
    apply_rate: float | None = None
    total_proposals: int
    applied_proposals: int
    discarded_proposals: int

    # Signal 2 — Proposal & Task Edit/Cancel Rate
    proposal_edit_rate: float | None = None
    avg_proposal_edits: float | None = None
    task_cancel_rate: float | None = None
    task_manual_edit_rate: float | None = None

    # Signal 3 — Completion & Adherence Rate
    task_completion_rate: float | None = None
    session_completion_rate: float | None = None
    session_early_stop_rate: float | None = None
    mean_actual_to_planned_ratio: float | None = None

    # Signal 4 — Mastery & Calibration
    mastery_delta: float | None = None
    milestones_with_repeat_proofs: int
    mean_concept_mastery: float | None = None
    mean_calibration_error: float | None = None
    illusion_of_competence_rate: float | None = None
    proof_attempts_count: int
    concept_masteries_count: int

    insufficient_data_signals: list[str] = Field(default_factory=list)
    ai_call_summary: AdminAICallSummaryResponse = Field(default_factory=AdminAICallSummaryResponse)


@router.get(
    "/ai-quality",
    response_model=AdminAIQualityTelemetryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get system-wide or user-scoped AI quality telemetry signals (ADMIN role required, UC-28)",
)
async def get_admin_ai_quality_telemetry(
    window_days: int | None = Query(default=30, ge=1, le=365),
    all_time: bool = Query(default=False),
    user_id: UUID | None = Query(default=None),
    roadmap_id: UUID | None = Query(default=None),
    admin_user: UserSnapshotDTO = Depends(get_current_evaluation_admin_user),
    use_case: ComputeAdminAIQualityTelemetryUseCase = Depends(
        get_admin_ai_quality_telemetry_use_case
    ),
) -> AdminAIQualityTelemetryResponse:
    effective_window_days = None if all_time else window_days
    try:
        report = await use_case.execute(
            actor_role=admin_user.role,
            window_days=effective_window_days,
            user_id=user_id,
            roadmap_id=roadmap_id,
        )
    except AdminTelemetryForbiddenError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=exc.message,
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    return AdminAIQualityTelemetryResponse(
        scope=report.scope,
        user_id=report.user_id,
        roadmap_id=report.roadmap_id,
        window_days=report.window_days,
        generated_at=report.generated_at,
        active_users_count=report.active_users_count,
        total_roadmaps_count=report.total_roadmaps_count,
        apply_rate=report.apply_rate,
        total_proposals=report.total_proposals,
        applied_proposals=report.applied_proposals,
        discarded_proposals=report.discarded_proposals,
        proposal_edit_rate=report.proposal_edit_rate,
        avg_proposal_edits=report.avg_proposal_edits,
        task_cancel_rate=report.task_cancel_rate,
        task_manual_edit_rate=report.task_manual_edit_rate,
        task_completion_rate=report.task_completion_rate,
        session_completion_rate=report.session_completion_rate,
        session_early_stop_rate=report.session_early_stop_rate,
        mean_actual_to_planned_ratio=report.mean_actual_to_planned_ratio,
        mastery_delta=report.mastery_delta,
        milestones_with_repeat_proofs=report.milestones_with_repeat_proofs,
        mean_concept_mastery=report.mean_concept_mastery,
        mean_calibration_error=report.mean_calibration_error,
        illusion_of_competence_rate=report.illusion_of_competence_rate,
        proof_attempts_count=report.proof_attempts_count,
        concept_masteries_count=report.concept_masteries_count,
        insufficient_data_signals=list(report.insufficient_data_signals),
        ai_call_summary=AdminAICallSummaryResponse(
            total_calls=report.ai_call_summary.total_calls,
            success_calls=report.ai_call_summary.success_calls,
            failed_calls=report.ai_call_summary.failed_calls,
            timeout_calls=report.ai_call_summary.timeout_calls,
            rate_limited_calls=report.ai_call_summary.rate_limited_calls,
            prompt_tokens=report.ai_call_summary.prompt_tokens,
            completion_tokens=report.ai_call_summary.completion_tokens,
            estimated_cost_usd=report.ai_call_summary.estimated_cost_usd,
            unpriced_calls=report.ai_call_summary.unpriced_calls,
            incomplete_cost_calls=report.ai_call_summary.incomplete_cost_calls,
            cost_completeness_status=report.ai_call_summary.cost_completeness_status,
        ),
    )
