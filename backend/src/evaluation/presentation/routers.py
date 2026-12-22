from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse

from src.account.public_api import QuotaExceededError
from src.evaluation.application.dtos.dashboard_dtos import (
    DashboardSummaryResponseDTO,
)
from src.evaluation.application.dtos.intelligence import (
    DueConceptReviewDTO,
    GenerateMonthlyReviewRequestDTO,
    GenerateProofResponseDTO,
    GenerateWeeklyReviewRequestDTO,
    LatestMilestoneProofResponseDTO,
    MilestoneProofResponseDTO,
    MilestoneProofSummaryDTO,
    SubmitProofRequestDTO,
    WeeklyReviewResponseDTO,
)
from src.evaluation.application.ports.intelligence_repository_port import (
    DuplicateWeeklyReviewConflictError,
)
from src.evaluation.application.use_cases.analytics import (
    GetAnalyticsSummaryUseCase,
    GetEvidenceTimelineUseCase,
    GetWeeklyAnalyticsUseCase,
)
from src.evaluation.application.use_cases.dashboard_summary import (
    GetDashboardSummaryUseCase,
)
from src.evaluation.application.use_cases.intelligence import (
    EvaluationResourceNotFoundError,
    GenerateMilestoneProofUseCase,
    GenerateMonthlyReviewUseCase,
    GenerateWeeklyReviewUseCase,
    GetLatestMilestoneProofUseCase,
    GetLatestWeeklyReviewUseCase,
    ListMilestoneProofsUseCase,
    ListWeeklyReviewsUseCase,
    SubmitMilestoneProofUseCase,
)
from src.evaluation.application.use_cases.prove_mode import ListDueConceptReviewsUseCase
from src.evaluation.domain.exceptions import (
    ProofAlreadyGradedError,
    ProveAttemptBlockedError,
    ProveGradingUnavailableError,
)
from src.evaluation.presentation.deps import (
    get_analytics_summary_use_case,
    get_current_evaluation_learner_id,
    get_dashboard_summary_use_case,
    get_evidence_timeline_use_case,
    get_generate_monthly_review_use_case,
    get_generate_proof_use_case,
    get_generate_weekly_review_use_case,
    get_latest_milestone_proof_use_case,
    get_latest_weekly_review_use_case,
    get_list_due_concept_reviews_use_case,
    get_list_milestone_proofs_use_case,
    get_list_monthly_reviews_use_case,
    get_list_weekly_reviews_use_case,
    get_submit_proof_use_case,
    get_weekly_analytics_use_case,
)
from src.evaluation.presentation.schemas.analytics_schemas import (
    AnalyticsDailyMetricResponse,
    AnalyticsSummaryResponse,
    AnalyticsWeeklyCheckinSummaryResponse,
    AnalyticsWeeklyResponse,
    EvidenceSessionItemResponse,
    EvidenceTimelineResponse,
)

router = APIRouter(prefix="/api/v1/evaluation", tags=["Evaluation & Analytics"])
analytics_router = APIRouter(prefix="/api/v1/analytics", tags=["Analytics"])


@router.get("/status")
async def get_evaluation_context_status() -> dict[str, str]:
    """Bounded Context 4 health/status endpoint (UC-14..UC-17, UC-19)."""
    return {"context": "evaluation", "status": "ready"}


@router.get("/dashboard-summary", response_model=DashboardSummaryResponseDTO)
async def get_dashboard_summary(
    user_id: UUID = Depends(get_current_evaluation_learner_id),
    use_case: GetDashboardSummaryUseCase = Depends(get_dashboard_summary_use_case),
) -> DashboardSummaryResponseDTO:
    """Trả về tổng quan bảng điều khiển Dashboard cá nhân hóa của người học."""
    return await use_case.execute(user_id)


@router.get(
    "/proofs",
    response_model=list[MilestoneProofSummaryDTO],
    status_code=status.HTTP_200_OK,
    summary="List learner Prove Mode history with calibration gap metrics (UC-20)",
)
async def list_milestone_proofs(
    roadmap_id: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    user_id: UUID = Depends(get_current_evaluation_learner_id),
    use_case: ListMilestoneProofsUseCase = Depends(get_list_milestone_proofs_use_case),
) -> list[MilestoneProofSummaryDTO]:
    try:
        return await use_case.execute(user_id, roadmap_id=roadmap_id, limit=limit)
    except EvaluationResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Không tìm thấy lộ trình học.") from exc


@router.get(
    "/concepts/due-reviews",
    response_model=list[DueConceptReviewDTO],
    status_code=status.HTTP_200_OK,
)
async def list_due_concept_reviews(
    roadmap_id: UUID | None = None,
    limit: int = 20,
    user_id: UUID = Depends(get_current_evaluation_learner_id),
    use_case: ListDueConceptReviewsUseCase = Depends(get_list_due_concept_reviews_use_case),
) -> list[DueConceptReviewDTO]:
    try:
        return await use_case.execute(user_id, roadmap_id=roadmap_id, limit=limit)
    except EvaluationResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Không tìm thấy lộ trình học.") from exc


@router.get(
    "/milestones/{milestone_id}/proofs/latest",
    response_model=LatestMilestoneProofResponseDTO | None,
    status_code=status.HTTP_200_OK,
)
async def get_latest_milestone_proof(
    milestone_id: UUID,
    user_id: UUID = Depends(get_current_evaluation_learner_id),
    use_case: GetLatestMilestoneProofUseCase = Depends(get_latest_milestone_proof_use_case),
) -> LatestMilestoneProofResponseDTO | None:
    try:
        return await use_case.execute(user_id, milestone_id)
    except EvaluationResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Không tìm thấy cột mốc học tập.") from exc


@router.post(
    "/milestones/{milestone_id}/proofs/generate-jobs",
    response_model=GenerateProofResponseDTO,
    status_code=status.HTTP_202_ACCEPTED,
)
async def generate_milestone_proof(
    milestone_id: UUID,
    user_id: UUID = Depends(get_current_evaluation_learner_id),
    use_case: GenerateMilestoneProofUseCase = Depends(get_generate_proof_use_case),
) -> GenerateProofResponseDTO | JSONResponse:
    try:
        return await use_case.execute(user_id, milestone_id)
    except QuotaExceededError as exc:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"code": exc.code, "message": exc.message, "detail": exc.message},
        )
    except ProveAttemptBlockedError as exc:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "code": exc.code,
                "detail": exc.message,
                "details": {
                    "retry_at": exc.retry_at.isoformat() if exc.retry_at else None,
                    "incomplete_task_titles": list(exc.incomplete_task_titles),
                },
            },
        )
    except EvaluationResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Không tìm thấy cột mốc học tập.") from exc


@router.post(
    "/milestones/{milestone_id}/proofs/{proof_id}/submit",
    response_model=MilestoneProofResponseDTO,
)
async def submit_milestone_proof(
    milestone_id: UUID,
    proof_id: UUID,
    request: SubmitProofRequestDTO,
    user_id: UUID = Depends(get_current_evaluation_learner_id),
    use_case: SubmitMilestoneProofUseCase = Depends(get_submit_proof_use_case),
) -> MilestoneProofResponseDTO | JSONResponse:
    try:
        return await use_case.execute(user_id, milestone_id, proof_id, request)
    except QuotaExceededError as exc:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"code": exc.code, "message": exc.message, "detail": exc.message},
        )
    except ProofAlreadyGradedError as exc:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"code": exc.code, "detail": exc.message},
        )
    except ProveGradingUnavailableError as exc:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"code": exc.code, "detail": exc.message},
        )
    except EvaluationResourceNotFoundError as exc:
        raise HTTPException(
            status_code=404, detail="Không tìm thấy bài kiểm tra kiến thức."
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.post(
    "/weekly-reviews/generate-jobs",
    response_model=WeeklyReviewResponseDTO,
    status_code=status.HTTP_202_ACCEPTED,
)
async def generate_weekly_review(
    request: GenerateWeeklyReviewRequestDTO,
    user_id: UUID = Depends(get_current_evaluation_learner_id),
    use_case: GenerateWeeklyReviewUseCase = Depends(get_generate_weekly_review_use_case),
) -> WeeklyReviewResponseDTO | JSONResponse:
    try:
        return await use_case.execute(user_id, request)
    except QuotaExceededError as exc:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"code": exc.code, "message": exc.message, "detail": exc.message},
        )
    except DuplicateWeeklyReviewConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except EvaluationResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Không tìm thấy lộ trình học.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post(
    "/monthly-reviews/generate-jobs",
    response_model=WeeklyReviewResponseDTO,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Deterministic monthly SRL review (trend, weekly commitment follow-through, mastery)",
)
async def generate_monthly_review(
    request: GenerateMonthlyReviewRequestDTO,
    user_id: UUID = Depends(get_current_evaluation_learner_id),
    use_case: GenerateMonthlyReviewUseCase = Depends(get_generate_monthly_review_use_case),
) -> WeeklyReviewResponseDTO | JSONResponse:
    try:
        return await use_case.execute(user_id, request)
    except QuotaExceededError as exc:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"code": exc.code, "message": exc.message, "detail": exc.message},
        )
    except DuplicateWeeklyReviewConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except EvaluationResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Không tìm thấy lộ trình học.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get(
    "/monthly-reviews",
    response_model=list[WeeklyReviewResponseDTO],
    status_code=status.HTTP_200_OK,
    summary="List monthly SRL reviews optionally filtered by roadmap",
)
async def list_monthly_reviews(
    roadmap_id: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=24)] = 6,
    user_id: UUID = Depends(get_current_evaluation_learner_id),
    use_case: ListWeeklyReviewsUseCase = Depends(get_list_monthly_reviews_use_case),
) -> list[WeeklyReviewResponseDTO]:
    try:
        return await use_case.execute(user_id, roadmap_id=roadmap_id, limit=limit)
    except EvaluationResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Không tìm thấy lộ trình học.") from exc


@router.get(
    "/weekly-reviews",
    response_model=list[WeeklyReviewResponseDTO],
    status_code=status.HTTP_200_OK,
    summary="List historical SRL Weekly Reviews optionally filtered by roadmap (UC-21)",
)
async def list_weekly_reviews(
    roadmap_id: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 12,
    user_id: UUID = Depends(get_current_evaluation_learner_id),
    use_case: ListWeeklyReviewsUseCase = Depends(get_list_weekly_reviews_use_case),
) -> list[WeeklyReviewResponseDTO]:
    try:
        return await use_case.execute(user_id, roadmap_id=roadmap_id, limit=limit)
    except EvaluationResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Không tìm thấy lộ trình học.") from exc


@router.get("/weekly-reviews/latest", response_model=WeeklyReviewResponseDTO)
async def latest_weekly_review(
    roadmap_id: Annotated[UUID | None, Query()] = None,
    user_id: UUID = Depends(get_current_evaluation_learner_id),
    use_case: GetLatestWeeklyReviewUseCase = Depends(get_latest_weekly_review_use_case),
) -> WeeklyReviewResponseDTO:
    try:
        return await use_case.execute(user_id, roadmap_id=roadmap_id)
    except EvaluationResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Chưa có bản tổng kết tuần nào.") from exc


@analytics_router.get(
    "/summary",
    response_model=AnalyticsSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get quantitative analytics summary including WRLS, Adherence & Completion Rate (UC-19)",
)
async def get_analytics_summary(
    roadmap_id: Annotated[UUID | None, Query()] = None,
    user_id: UUID = Depends(get_current_evaluation_learner_id),
    use_case: GetAnalyticsSummaryUseCase = Depends(get_analytics_summary_use_case),
) -> AnalyticsSummaryResponse:
    try:
        dto = await use_case.execute(user_id, roadmap_id=roadmap_id)
    except EvaluationResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Không tìm thấy lộ trình học.") from exc
    return AnalyticsSummaryResponse(
        total_focused_hours=dto.total_focused_hours,
        weekly_study_hours=dto.weekly_study_hours,
        task_completion_rate=dto.task_completion_rate,
        plan_adherence_rate=dto.plan_adherence_rate,
        weekly_recovered_learning_sessions=dto.weekly_recovered_learning_sessions,
        completed_tasks_count=dto.completed_tasks_count,
        total_tasks_count=dto.total_tasks_count,
        active_streak_days=dto.active_streak_days,
        average_focus_score=dto.average_focus_score,
        daily_metrics=[
            AnalyticsDailyMetricResponse(
                date=m.date,
                day_label=m.day_label,
                minutes_studied=m.minutes_studied,
                pomodoros_completed=m.pomodoros_completed,
                sessions_count=m.sessions_count,
                is_today=m.is_today,
            )
            for m in dto.daily_metrics
        ],
    )


@analytics_router.get(
    "/weekly",
    response_model=AnalyticsWeeklyResponse,
    status_code=status.HTTP_200_OK,
    summary="Get 7-day breakdown, WRLS, adherence, and check-in stats (UC-19)",
)
async def get_weekly_analytics(
    user_id: UUID = Depends(get_current_evaluation_learner_id),
    use_case: GetWeeklyAnalyticsUseCase = Depends(get_weekly_analytics_use_case),
    week_start: Annotated[date | None, Query()] = None,
    roadmap_id: Annotated[UUID | None, Query()] = None,
) -> AnalyticsWeeklyResponse:
    try:
        dto = await use_case.execute(user_id, week_start=week_start, roadmap_id=roadmap_id)
    except EvaluationResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Không tìm thấy lộ trình học.") from exc
    return AnalyticsWeeklyResponse(
        week_start=dto.week_start,
        week_end=dto.week_end,
        total_focused_hours=dto.total_focused_hours,
        completed_sessions_count=dto.completed_sessions_count,
        completed_tasks_count=dto.completed_tasks_count,
        total_scheduled_tasks_count=dto.total_scheduled_tasks_count,
        task_completion_rate=dto.task_completion_rate,
        plan_adherence_rate=dto.plan_adherence_rate,
        weekly_recovered_learning_sessions=dto.weekly_recovered_learning_sessions,
        daily_breakdown=[
            AnalyticsDailyMetricResponse(
                date=m.date,
                day_label=m.day_label,
                minutes_studied=m.minutes_studied,
                pomodoros_completed=m.pomodoros_completed,
                sessions_count=m.sessions_count,
                is_today=m.is_today,
            )
            for m in dto.daily_breakdown
        ],
        checkin_summary=AnalyticsWeeklyCheckinSummaryResponse(
            checkin_count=dto.checkin_summary.checkin_count,
            avg_focus_level=dto.checkin_summary.avg_focus_level,
            avg_perceived_difficulty=dto.checkin_summary.avg_perceived_difficulty,
            time_sufficiency_counts=dict(dto.checkin_summary.time_sufficiency_counts),
        ),
    )


@analytics_router.get(
    "/evidence-timeline",
    response_model=EvidenceTimelineResponse,
    status_code=status.HTTP_200_OK,
    summary="Get paginated study session evidence timeline with takeaways and check-ins (UC-19)",
)
async def get_evidence_timeline(
    roadmap_id: Annotated[UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    user_id: UUID = Depends(get_current_evaluation_learner_id),
    use_case: GetEvidenceTimelineUseCase = Depends(get_evidence_timeline_use_case),
) -> EvidenceTimelineResponse:
    try:
        dto = await use_case.execute(
            user_id,
            roadmap_id=roadmap_id,
            limit=limit,
            offset=offset,
        )
    except EvaluationResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Không tìm thấy lộ trình học.") from exc
    return EvidenceTimelineResponse(
        items=[
            EvidenceSessionItemResponse(
                session_id=item.session_id,
                roadmap_id=item.roadmap_id,
                roadmap_title=item.roadmap_title,
                started_at=item.started_at,
                ended_at=item.ended_at,
                planned_minutes=item.planned_minutes,
                actual_minutes=item.actual_minutes,
                status=item.status,
                session_mode=item.session_mode,
                takeaway_content=item.takeaway_content,
                takeaway_self_confidence=item.takeaway_self_confidence,
                checkin_time_sufficiency=item.checkin_time_sufficiency,
                checkin_perceived_difficulty=item.checkin_perceived_difficulty,
                checkin_focus_level=item.checkin_focus_level,
                task_titles=list(item.task_titles),
            )
            for item in dto.items
        ],
        total=dto.total,
    )
