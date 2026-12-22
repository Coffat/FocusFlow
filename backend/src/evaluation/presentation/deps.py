import inspect
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import ExpiredSignatureError, PyJWTError
from sqlalchemy.ext.asyncio import AsyncSession

from src.account.public_api import (
    AIUsageQueryPort,
    LearnerMemoryQueryPort,
    QuotaFacadePort,
    UserQueryPort,
    UserSnapshotDTO,
    create_ai_usage_query_port,
    create_learner_memory_query_port,
    create_quota_facade,
    create_user_query_port,
)
from src.evaluation.application.dtos.intelligence import (
    GenerateMonthlyReviewRequestDTO,
    GenerateWeeklyReviewRequestDTO,
    WeeklyReviewResponseDTO,
)
from src.evaluation.application.ports.intelligence_repository_port import (
    EvaluationIntelligenceRepositoryPort,
)
from src.evaluation.application.ports.quality_telemetry_repository_port import (
    EvaluationQualityTelemetryRepositoryPort,
)
from src.evaluation.application.use_cases.analytics import (
    GetAnalyticsSummaryUseCase,
    GetEvidenceTimelineUseCase,
    GetWeeklyAnalyticsUseCase,
)
from src.evaluation.application.use_cases.auto_periodic_reviews import (
    RunScheduledPeriodicReviewsUseCase,
)
from src.evaluation.application.use_cases.dashboard_summary import (
    GetDashboardSummaryUseCase,
)
from src.evaluation.application.use_cases.intelligence import (
    GenerateMilestoneProofUseCase,
    GenerateMonthlyReviewUseCase,
    GenerateWeeklyReviewUseCase,
    GetLatestMilestoneProofUseCase,
    GetLatestWeeklyReviewUseCase,
    ListMilestoneProofsUseCase,
    ListWeeklyReviewsUseCase,
    SubmitMilestoneProofUseCase,
    WeeklyReviewWriteScope,
)
from src.evaluation.application.use_cases.prove_mode import ListDueConceptReviewsUseCase
from src.evaluation.application.use_cases.quality_telemetry import (
    ComputeAdminAIQualityTelemetryUseCase,
    ComputeUserSignalQualityTelemetryUseCase,
)
from src.evaluation.infrastructure.repositories.intelligence_repository import (
    SqlAlchemyEvaluationIntelligenceRepository,
)
from src.evaluation.infrastructure.repositories.quality_telemetry_repository import (
    SqlAlchemyEvaluationQualityTelemetryRepository,
)
from src.execution.public_api import (
    ExecutionDashboardQueryPort,
    ExecutionQualityTelemetryPort,
    MilestoneEvidenceQueryPort,
    WeeklyExecutionMetricsQueryPort,
    create_execution_dashboard_query_port,
    create_execution_quality_telemetry_port,
    create_milestone_evidence_port,
    create_weekly_execution_metrics_port,
)
from src.planning.public_api import (
    MilestoneOwnershipQueryPort,
    PlanningDashboardQueryPort,
    PlanningExecutionBridgePort,
    PlanningQualityTelemetryPort,
    create_milestone_ownership_port,
    create_planning_dashboard_query_port,
    create_planning_execution_bridge,
    create_planning_quality_telemetry_port,
    create_planning_read_query_port,
)
from src.shared_kernel.application.audit import emit_audit_event
from src.shared_kernel.application.event_bus import OutboxRepositoryPort
from src.shared_kernel.application.harness.workflow_port import WorkflowRepositoryPort
from src.shared_kernel.application.llm_port import LLMProviderPort
from src.shared_kernel.application.uow import AsyncUnitOfWork
from src.shared_kernel.config import get_settings
from src.shared_kernel.domain.model_pricing import ModelPricingOverride
from src.shared_kernel.infrastructure.database.session import (
    async_session_factory,
    get_async_session,
)
from src.shared_kernel.infrastructure.database.sqlalchemy_uow import SqlAlchemyUnitOfWork
from src.shared_kernel.infrastructure.external_ai.circuit_breaker import (
    wrap_with_circuit_breaker,
)
from src.shared_kernel.infrastructure.external_ai.litellm_adapter import LiteLLMAdapter
from src.shared_kernel.infrastructure.outbox.repository import SqlAlchemyOutboxRepository
from src.shared_kernel.infrastructure.workflow.repository import SqlAlchemyWorkflowRepository

security_bearer = HTTPBearer(auto_error=False)


async def get_evaluation_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Composition root dependency for Evaluation Bounded Context."""
    async for session in get_async_session():
        yield session


def get_evaluation_uow(
    session: AsyncSession = Depends(get_evaluation_db_session),
) -> AsyncUnitOfWork:
    return SqlAlchemyUnitOfWork(session)


def get_intelligence_repository(
    session: AsyncSession = Depends(get_evaluation_db_session),
) -> EvaluationIntelligenceRepositoryPort:
    return SqlAlchemyEvaluationIntelligenceRepository(session)


def get_milestone_ownership_port(
    session: AsyncSession = Depends(get_evaluation_db_session),
) -> MilestoneOwnershipQueryPort:
    return create_milestone_ownership_port(session)


def get_evaluation_user_query_port(
    session: AsyncSession = Depends(get_evaluation_db_session),
) -> UserQueryPort:
    return create_user_query_port(session)


def get_evaluation_learner_memory_port(
    session: AsyncSession = Depends(get_evaluation_db_session),
) -> LearnerMemoryQueryPort:
    return create_learner_memory_query_port(session)


def get_evaluation_ai_usage_port(
    session: AsyncSession = Depends(get_evaluation_db_session),
) -> AIUsageQueryPort:
    return create_ai_usage_query_port(session)


def get_weekly_execution_metrics_port(
    session: AsyncSession = Depends(get_evaluation_db_session),
) -> WeeklyExecutionMetricsQueryPort:
    return create_weekly_execution_metrics_port(session)


def get_milestone_evidence_port(
    session: AsyncSession = Depends(get_evaluation_db_session),
) -> MilestoneEvidenceQueryPort:
    return create_milestone_evidence_port(session)


def get_evaluation_workflow_repository(
    session: AsyncSession = Depends(get_evaluation_db_session),
) -> WorkflowRepositoryPort:
    return SqlAlchemyWorkflowRepository(session)


def get_evaluation_outbox_repository(
    session: AsyncSession = Depends(get_evaluation_db_session),
) -> OutboxRepositoryPort:
    return SqlAlchemyOutboxRepository(session)


def get_evaluation_planning_bridge(
    session: AsyncSession = Depends(get_evaluation_db_session),
) -> PlanningExecutionBridgePort:
    return create_planning_execution_bridge(session)


async def get_evaluation_llm_provider() -> LLMProviderPort:
    from src.shared_kernel.infrastructure.external_ai.provider_config_runtime import (
        resolve_llm_settings,
    )

    settings = await resolve_llm_settings(get_settings())
    provider: LLMProviderPort = LiteLLMAdapter(settings=settings)
    if not settings.ai_circuit_breaker_enabled:
        return provider
    return wrap_with_circuit_breaker(provider, provider_name="litellm")


class _AutonomousEvaluationQuotaFacade(QuotaFacadePort):
    """Wraps canonical Account QuotaFacadeAdapter in short-lived autonomous DB transactions.

    Ensures 2-phase quota reservations (RESERVE -> COMMIT | RELEASE) commit immediately
    without holding row locks across external LLM calls and survive multi-phase use cases
    (e.g., GenerateWeeklyReviewUseCase) that close their read session before LLM execution.
    """

    def __init__(self, session_factory: Any = None) -> None:
        self._session_factory = session_factory or async_session_factory

    async def check_quota_available(
        self,
        user_id: UUID,
        min_credits: int = 1,
    ) -> bool:
        async with self._session_factory() as session:
            facade = create_quota_facade(session)
            available = await facade.check_quota_available(user_id, min_credits=min_credits)
            await session.commit()
            return available

    async def reserve_quota(
        self,
        user_id: UUID,
        operation_type: str = "ROADMAP_GEN",
        cost: int = 1,
        ttl_seconds: int = 120,
    ) -> UUID:
        async with self._session_factory() as session:
            facade = create_quota_facade(session)
            reservation_id = await facade.reserve_quota(
                user_id,
                operation_type=operation_type,
                cost=cost,
                ttl_seconds=ttl_seconds,
            )
            await session.commit()
            return reservation_id

    async def commit_reservation(
        self,
        reservation_id: UUID,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        model_name: str = "gemini-3.8-flash",
    ) -> None:
        async with self._session_factory() as session:
            facade = create_quota_facade(session)
            await facade.commit_reservation(
                reservation_id,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                model_name=model_name,
            )
            await session.commit()

    async def release_reservation(
        self,
        reservation_id: UUID,
        reason: str = "RELEASED",
    ) -> None:
        async with self._session_factory() as session:
            facade = create_quota_facade(session)
            await facade.release_reservation(reservation_id, reason=reason)
            await session.commit()

    async def extend_reservation_ttl(
        self,
        reservation_id: UUID,
        *,
        ttl_seconds: int = 120,
    ) -> bool:
        async with self._session_factory() as session:
            facade = create_quota_facade(session)
            extended = await facade.extend_reservation_ttl(
                reservation_id,
                ttl_seconds=ttl_seconds,
            )
            await session.commit()
            return extended

    async def expire_stale_reservations(self, now: datetime | None = None) -> int:
        async with self._session_factory() as session:
            facade = create_quota_facade(session)
            count = await facade.expire_stale_reservations(now=now)
            await session.commit()
            return count

    async def record_attempt_usage(
        self,
        *,
        user_id: UUID,
        action_type: str,
        requested_model: str = "gemini-3.8-flash",
        resolved_model: str | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        thinking_tokens: int = 0,
        latency_ms: int = 0,
        status: Literal["SUCCESS", "FAILED", "RATE_LIMITED", "TIMEOUT"] = "SUCCESS",
        usage_completeness: Literal["COMPLETE", "PARTIAL", "UNKNOWN"] = "COMPLETE",
        usage_source: Literal[
            "GATEWAY_TELEMETRY", "CACHE", "ESTIMATED", "UNKNOWN"
        ] = "GATEWAY_TELEMETRY",
        error_code: str | None = None,
        error_message: str | None = None,
        attempt_no: int = 1,
        idempotency_key: str | None = None,
        reservation_id: UUID | None = None,
        pricing_override: ModelPricingOverride | None = None,
    ) -> Any:
        async with self._session_factory() as session:
            facade = create_quota_facade(session)
            res = await facade.record_attempt_usage(
                user_id=user_id,
                action_type=action_type,
                requested_model=requested_model,
                resolved_model=resolved_model,
                pricing_override=pricing_override,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                thinking_tokens=thinking_tokens,
                latency_ms=latency_ms,
                status=status,
                usage_completeness=usage_completeness,
                usage_source=usage_source,
                error_code=error_code,
                error_message=error_message,
                attempt_no=attempt_no,
                idempotency_key=idempotency_key,
                reservation_id=reservation_id,
            )
            await session.commit()
            return res


def get_evaluation_quota_port() -> QuotaFacadePort:
    return _AutonomousEvaluationQuotaFacade()


@asynccontextmanager
async def _open_weekly_review_write_scope(
    session_factory: Any = None,
) -> AsyncGenerator[WeeklyReviewWriteScope, None]:
    maker = session_factory or async_session_factory
    async with maker() as write_session:
        yield WeeklyReviewWriteScope(
            uow=SqlAlchemyUnitOfWork(write_session),
            repository=SqlAlchemyEvaluationIntelligenceRepository(write_session),
            learner_memory_port=create_learner_memory_query_port(write_session),
            workflow_repo=SqlAlchemyWorkflowRepository(write_session),
            outbox_repo=SqlAlchemyOutboxRepository(write_session),
        )


class _ScopedWeeklyReviewGenerator:
    """Runs GenerateWeeklyReviewUseCase in an isolated short-lived read/write session lifecycle."""

    def __init__(
        self,
        *,
        discovery_session: AsyncSession,
        session_factory: Any,
        llm_provider: LLMProviderPort,
        quota_port: QuotaFacadePort,
    ) -> None:
        self._discovery_session = discovery_session
        self._session_factory = session_factory
        self._llm_provider = llm_provider
        self._quota_port = quota_port

    async def execute(
        self,
        user_id: UUID,
        request: GenerateWeeklyReviewRequestDTO,
    ) -> WeeklyReviewResponseDTO:
        # Release any open discovery read transaction before external LLM execution.
        await self._discovery_session.rollback()
        async with self._session_factory() as exec_session:
            use_case = GenerateWeeklyReviewUseCase(
                SqlAlchemyEvaluationIntelligenceRepository(exec_session),
                create_milestone_ownership_port(exec_session),
                SqlAlchemyUnitOfWork(exec_session),
                learner_memory_port=create_learner_memory_query_port(exec_session),
                execution_metrics_port=create_weekly_execution_metrics_port(exec_session),
                workflow_repo=SqlAlchemyWorkflowRepository(exec_session),
                llm_provider=self._llm_provider,
                quota_port=self._quota_port,
                write_scope_factory=lambda: _open_weekly_review_write_scope(self._session_factory),
                outbox_repo=SqlAlchemyOutboxRepository(exec_session),
                planning_bridge=create_planning_execution_bridge(exec_session),
            )
            return await use_case.execute(user_id, request)


class _ScopedMonthlyReviewGenerator:
    """Runs GenerateMonthlyReviewUseCase in an isolated short-lived read/write session lifecycle."""

    def __init__(
        self,
        *,
        discovery_session: AsyncSession,
        session_factory: Any,
        llm_provider: LLMProviderPort,
        quota_port: QuotaFacadePort,
    ) -> None:
        self._discovery_session = discovery_session
        self._session_factory = session_factory
        self._llm_provider = llm_provider
        self._quota_port = quota_port

    async def execute(
        self,
        user_id: UUID,
        request: GenerateMonthlyReviewRequestDTO,
    ) -> WeeklyReviewResponseDTO:
        # Release any open discovery read transaction before external LLM execution.
        await self._discovery_session.rollback()
        async with self._session_factory() as exec_session:
            use_case = GenerateMonthlyReviewUseCase(
                SqlAlchemyEvaluationIntelligenceRepository(exec_session),
                create_milestone_ownership_port(exec_session),
                SqlAlchemyUnitOfWork(exec_session),
                learner_memory_port=create_learner_memory_query_port(exec_session),
                execution_metrics_port=create_weekly_execution_metrics_port(exec_session),
                workflow_repo=SqlAlchemyWorkflowRepository(exec_session),
                llm_provider=self._llm_provider,
                quota_port=self._quota_port,
                write_scope_factory=lambda: _open_weekly_review_write_scope(self._session_factory),
                planning_bridge=create_planning_execution_bridge(exec_session),
            )
            return await use_case.execute(user_id, request)


async def build_scheduled_periodic_reviews_use_case(
    session: AsyncSession,
    *,
    session_factory: Any = None,
    llm_provider: LLMProviderPort | None = None,
    quota_port: QuotaFacadePort | None = None,
) -> RunScheduledPeriodicReviewsUseCase:
    """Composition root factory for Taskiq scheduled Weekly & Monthly review jobs."""
    maker = session_factory or async_session_factory
    resolved_llm = llm_provider if llm_provider is not None else await get_evaluation_llm_provider()
    resolved_quota = (
        quota_port if quota_port is not None else _AutonomousEvaluationQuotaFacade(maker)
    )
    return RunScheduledPeriodicReviewsUseCase(
        planning_read_port=create_planning_read_query_port(session),
        user_query_port=create_user_query_port(session),
        intelligence_repo=SqlAlchemyEvaluationIntelligenceRepository(session),
        weekly_metrics_port=create_weekly_execution_metrics_port(session),
        weekly_review_generator=_ScopedWeeklyReviewGenerator(
            discovery_session=session,
            session_factory=maker,
            llm_provider=resolved_llm,
            quota_port=resolved_quota,
        ),
        monthly_review_generator=_ScopedMonthlyReviewGenerator(
            discovery_session=session,
            session_factory=maker,
            llm_provider=resolved_llm,
            quota_port=resolved_quota,
        ),
    )


async def get_current_evaluation_learner_id(
    request: Request,
    bearer: HTTPAuthorizationCredentials | None = Depends(security_bearer),
    users: UserQueryPort = Depends(get_evaluation_user_query_port),
) -> UUID:
    overrides = getattr(request.app, "dependency_overrides", {})
    for dep_fn, override_fn in overrides.items():
        if getattr(dep_fn, "__name__", "") in (
            "get_current_learner_id",
            "get_current_evaluation_learner_id",
        ):
            res = override_fn()
            if inspect.isawaitable(res):
                res = await res
            if isinstance(res, UUID):
                return res
            return UUID(str(res))

    token = bearer.credentials if bearer else request.cookies.get("access_token")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Vui lòng đăng nhập để tiếp tục.",
        )
    try:
        settings = get_settings()
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
        if payload.get("type") != "access":
            raise HTTPException(status_code=401, detail="Phiên đăng nhập không hợp lệ.")
        user_id = UUID(str(payload["sub"]))
    except ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=401, detail="Phiên đăng nhập đã hết hạn, vui lòng đăng nhập lại."
        ) from exc
    except (PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(status_code=401, detail="Phiên đăng nhập không hợp lệ.") from exc
    user = await users.get_user_by_id(user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="Không tìm thấy tài khoản người dùng.")
    return user_id


async def get_current_evaluation_admin_user(
    request: Request,
    bearer: HTTPAuthorizationCredentials | None = Depends(security_bearer),
    users: UserQueryPort = Depends(get_evaluation_user_query_port),
) -> UserSnapshotDTO:
    """Authenticate JWT cookie/bearer and enforce ADMIN role via Account public_api (ADR-008)."""
    token = bearer.credentials if bearer else request.cookies.get("access_token")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Vui lòng đăng nhập để tiếp tục.",
        )
    try:
        settings = get_settings()
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
        if payload.get("type") != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Phiên đăng nhập không hợp lệ.",
            )
        user_id = UUID(str(payload["sub"]))
    except ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Phiên đăng nhập đã hết hạn, vui lòng đăng nhập lại.",
        ) from exc
    except (PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Phiên đăng nhập không hợp lệ.",
        ) from exc

    user = await users.get_user_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Không tìm thấy tài khoản người dùng.",
        )
    if user.is_locked:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản đã bị khóa.",
        )
    if user.role.upper() != "ADMIN":
        emit_audit_event(
            "security.admin_access_denied",
            actor_id=str(user.id),
            outcome="DENIED",
            path=request.url.path,
            method=request.method,
            client_ip=request.client.host if request.client else None,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bạn cần quyền quản trị viên để truy cập tính năng này.",
        )
    return user


def get_list_due_concept_reviews_use_case(
    learner_memory_port: LearnerMemoryQueryPort = Depends(get_evaluation_learner_memory_port),
    planning_bridge: PlanningExecutionBridgePort = Depends(get_evaluation_planning_bridge),
    ownership: MilestoneOwnershipQueryPort = Depends(get_milestone_ownership_port),
) -> ListDueConceptReviewsUseCase:
    return ListDueConceptReviewsUseCase(
        learner_memory_port, planning_bridge=planning_bridge, ownership=ownership
    )


def get_generate_proof_use_case(
    repository: EvaluationIntelligenceRepositoryPort = Depends(get_intelligence_repository),
    ownership: MilestoneOwnershipQueryPort = Depends(get_milestone_ownership_port),
    uow: AsyncUnitOfWork = Depends(get_evaluation_uow),
    learner_memory_port: LearnerMemoryQueryPort = Depends(get_evaluation_learner_memory_port),
    workflow_repo: WorkflowRepositoryPort = Depends(get_evaluation_workflow_repository),
    llm_provider: LLMProviderPort = Depends(get_evaluation_llm_provider),
    quota_port: QuotaFacadePort = Depends(get_evaluation_quota_port),
    evidence_port: MilestoneEvidenceQueryPort = Depends(get_milestone_evidence_port),
) -> GenerateMilestoneProofUseCase:
    return GenerateMilestoneProofUseCase(
        repository,
        ownership,
        uow,
        evidence_port=evidence_port,
        learner_memory_port=learner_memory_port,
        workflow_repo=workflow_repo,
        llm_provider=llm_provider,
        quota_port=quota_port,
    )


def get_latest_milestone_proof_use_case(
    repository: EvaluationIntelligenceRepositoryPort = Depends(get_intelligence_repository),
    ownership: MilestoneOwnershipQueryPort = Depends(get_milestone_ownership_port),
) -> GetLatestMilestoneProofUseCase:
    return GetLatestMilestoneProofUseCase(repository, ownership)


def get_submit_proof_use_case(
    repository: EvaluationIntelligenceRepositoryPort = Depends(get_intelligence_repository),
    uow: AsyncUnitOfWork = Depends(get_evaluation_uow),
    learner_memory_port: LearnerMemoryQueryPort = Depends(get_evaluation_learner_memory_port),
    workflow_repo: WorkflowRepositoryPort = Depends(get_evaluation_workflow_repository),
    llm_provider: LLMProviderPort = Depends(get_evaluation_llm_provider),
    quota_port: QuotaFacadePort = Depends(get_evaluation_quota_port),
    ownership: MilestoneOwnershipQueryPort | None = Depends(get_milestone_ownership_port),
    outbox_repo: OutboxRepositoryPort = Depends(get_evaluation_outbox_repository),
) -> SubmitMilestoneProofUseCase:
    effective_ownership = (
        ownership
        if hasattr(ownership, "get_milestone") or hasattr(ownership, "get_milestone_for_user")
        else None
    )
    return SubmitMilestoneProofUseCase(
        repository,
        uow,
        ownership=effective_ownership,
        learner_memory_port=learner_memory_port,
        workflow_repo=workflow_repo,
        llm_provider=llm_provider,
        quota_port=quota_port,
        outbox_repo=outbox_repo,
    )


def get_generate_weekly_review_use_case(
    repository: EvaluationIntelligenceRepositoryPort = Depends(get_intelligence_repository),
    ownership: MilestoneOwnershipQueryPort = Depends(get_milestone_ownership_port),
    uow: AsyncUnitOfWork = Depends(get_evaluation_uow),
    learner_memory_port: LearnerMemoryQueryPort = Depends(get_evaluation_learner_memory_port),
    execution_metrics_port: WeeklyExecutionMetricsQueryPort = Depends(
        get_weekly_execution_metrics_port
    ),
    workflow_repo: WorkflowRepositoryPort = Depends(get_evaluation_workflow_repository),
    llm_provider: LLMProviderPort = Depends(get_evaluation_llm_provider),
    quota_port: QuotaFacadePort = Depends(get_evaluation_quota_port),
    outbox_repo: OutboxRepositoryPort = Depends(get_evaluation_outbox_repository),
    planning_bridge: PlanningExecutionBridgePort = Depends(get_evaluation_planning_bridge),
) -> GenerateWeeklyReviewUseCase:
    return GenerateWeeklyReviewUseCase(
        repository,
        ownership,
        uow,
        learner_memory_port=learner_memory_port,
        execution_metrics_port=execution_metrics_port,
        workflow_repo=workflow_repo,
        llm_provider=llm_provider,
        quota_port=quota_port,
        write_scope_factory=_open_weekly_review_write_scope,
        outbox_repo=outbox_repo,
        planning_bridge=planning_bridge,
    )


def get_generate_monthly_review_use_case(
    repository: EvaluationIntelligenceRepositoryPort = Depends(get_intelligence_repository),
    ownership: MilestoneOwnershipQueryPort = Depends(get_milestone_ownership_port),
    uow: AsyncUnitOfWork = Depends(get_evaluation_uow),
    learner_memory_port: LearnerMemoryQueryPort = Depends(get_evaluation_learner_memory_port),
    execution_metrics_port: WeeklyExecutionMetricsQueryPort = Depends(
        get_weekly_execution_metrics_port
    ),
    workflow_repo: WorkflowRepositoryPort = Depends(get_evaluation_workflow_repository),
    llm_provider: LLMProviderPort = Depends(get_evaluation_llm_provider),
    quota_port: QuotaFacadePort = Depends(get_evaluation_quota_port),
    planning_bridge: PlanningExecutionBridgePort = Depends(get_evaluation_planning_bridge),
) -> GenerateMonthlyReviewUseCase:
    return GenerateMonthlyReviewUseCase(
        repository,
        ownership,
        uow,
        learner_memory_port=learner_memory_port,
        execution_metrics_port=execution_metrics_port,
        workflow_repo=workflow_repo,
        llm_provider=llm_provider,
        quota_port=quota_port,
        write_scope_factory=_open_weekly_review_write_scope,
        planning_bridge=planning_bridge,
    )


def get_list_monthly_reviews_use_case(
    repository: EvaluationIntelligenceRepositoryPort = Depends(get_intelligence_repository),
    ownership: MilestoneOwnershipQueryPort = Depends(get_milestone_ownership_port),
) -> ListWeeklyReviewsUseCase:
    return ListWeeklyReviewsUseCase(repository, ownership=ownership, cycle="MONTHLY")


def get_latest_weekly_review_use_case(
    repository: EvaluationIntelligenceRepositoryPort = Depends(get_intelligence_repository),
    ownership: MilestoneOwnershipQueryPort = Depends(get_milestone_ownership_port),
) -> GetLatestWeeklyReviewUseCase:
    return GetLatestWeeklyReviewUseCase(repository, ownership=ownership)


def get_list_weekly_reviews_use_case(
    repository: EvaluationIntelligenceRepositoryPort = Depends(get_intelligence_repository),
    ownership: MilestoneOwnershipQueryPort = Depends(get_milestone_ownership_port),
) -> ListWeeklyReviewsUseCase:
    return ListWeeklyReviewsUseCase(repository, ownership=ownership)


def get_list_milestone_proofs_use_case(
    repository: EvaluationIntelligenceRepositoryPort = Depends(get_intelligence_repository),
    planning_bridge: PlanningExecutionBridgePort = Depends(get_evaluation_planning_bridge),
    ownership: MilestoneOwnershipQueryPort = Depends(get_milestone_ownership_port),
) -> ListMilestoneProofsUseCase:
    return ListMilestoneProofsUseCase(
        repository,
        planning_bridge=planning_bridge,
        ownership=ownership,
    )


def get_planning_dashboard_port(
    session: AsyncSession = Depends(get_evaluation_db_session),
) -> PlanningDashboardQueryPort:
    return create_planning_dashboard_query_port(session)


def get_execution_dashboard_port(
    session: AsyncSession = Depends(get_evaluation_db_session),
) -> ExecutionDashboardQueryPort:
    return create_execution_dashboard_query_port(session)


def get_dashboard_summary_use_case(
    planning_port: PlanningDashboardQueryPort = Depends(get_planning_dashboard_port),
    execution_port: ExecutionDashboardQueryPort = Depends(get_execution_dashboard_port),
    intelligence_repo: EvaluationIntelligenceRepositoryPort = Depends(get_intelligence_repository),
    user_query_port: UserQueryPort = Depends(get_evaluation_user_query_port),
    planning_bridge: PlanningExecutionBridgePort = Depends(get_evaluation_planning_bridge),
) -> GetDashboardSummaryUseCase:
    return GetDashboardSummaryUseCase(
        planning_port,
        execution_port,
        intelligence_repo,
        user_query_port=user_query_port,
        planning_bridge=planning_bridge,
    )


def get_analytics_summary_use_case(
    execution_port: ExecutionDashboardQueryPort = Depends(get_execution_dashboard_port),
    user_query_port: UserQueryPort = Depends(get_evaluation_user_query_port),
    weekly_metrics_port: WeeklyExecutionMetricsQueryPort = Depends(
        get_weekly_execution_metrics_port
    ),
    ownership: MilestoneOwnershipQueryPort = Depends(get_milestone_ownership_port),
) -> GetAnalyticsSummaryUseCase:
    return GetAnalyticsSummaryUseCase(
        execution_dashboard_port=execution_port,
        user_query_port=user_query_port,
        weekly_metrics_port=weekly_metrics_port,
        ownership_port=ownership,
    )


def get_weekly_analytics_use_case(
    execution_port: ExecutionDashboardQueryPort = Depends(get_execution_dashboard_port),
    user_query_port: UserQueryPort = Depends(get_evaluation_user_query_port),
    weekly_metrics_port: WeeklyExecutionMetricsQueryPort = Depends(
        get_weekly_execution_metrics_port
    ),
    ownership: MilestoneOwnershipQueryPort = Depends(get_milestone_ownership_port),
) -> GetWeeklyAnalyticsUseCase:
    return GetWeeklyAnalyticsUseCase(
        execution_dashboard_port=execution_port,
        user_query_port=user_query_port,
        weekly_metrics_port=weekly_metrics_port,
        ownership_port=ownership,
    )


def get_evidence_timeline_use_case(
    execution_port: ExecutionDashboardQueryPort = Depends(get_execution_dashboard_port),
    ownership: MilestoneOwnershipQueryPort = Depends(get_milestone_ownership_port),
) -> GetEvidenceTimelineUseCase:
    return GetEvidenceTimelineUseCase(
        execution_dashboard_port=execution_port,
        ownership_port=ownership,
    )


def get_planning_quality_telemetry_port(
    session: AsyncSession = Depends(get_evaluation_db_session),
) -> PlanningQualityTelemetryPort:
    return create_planning_quality_telemetry_port(session)


def get_execution_quality_telemetry_port(
    session: AsyncSession = Depends(get_evaluation_db_session),
) -> ExecutionQualityTelemetryPort:
    return create_execution_quality_telemetry_port(session)


def get_evaluation_quality_telemetry_repository(
    session: AsyncSession = Depends(get_evaluation_db_session),
) -> EvaluationQualityTelemetryRepositoryPort:
    return SqlAlchemyEvaluationQualityTelemetryRepository(session)


def get_user_signal_quality_telemetry_use_case(
    planning_telemetry_port: PlanningQualityTelemetryPort = Depends(
        get_planning_quality_telemetry_port
    ),
    execution_telemetry_port: ExecutionQualityTelemetryPort = Depends(
        get_execution_quality_telemetry_port
    ),
    evaluation_telemetry_repo: EvaluationQualityTelemetryRepositoryPort = Depends(
        get_evaluation_quality_telemetry_repository
    ),
    learner_memory_port: LearnerMemoryQueryPort = Depends(get_evaluation_learner_memory_port),
) -> ComputeUserSignalQualityTelemetryUseCase:
    return ComputeUserSignalQualityTelemetryUseCase(
        planning_telemetry_port=planning_telemetry_port,
        execution_telemetry_port=execution_telemetry_port,
        evaluation_telemetry_repo=evaluation_telemetry_repo,
        learner_memory_port=learner_memory_port,
    )


def get_admin_ai_quality_telemetry_use_case(
    planning_telemetry_port: PlanningQualityTelemetryPort = Depends(
        get_planning_quality_telemetry_port
    ),
    execution_telemetry_port: ExecutionQualityTelemetryPort = Depends(
        get_execution_quality_telemetry_port
    ),
    evaluation_telemetry_repo: EvaluationQualityTelemetryRepositoryPort = Depends(
        get_evaluation_quality_telemetry_repository
    ),
    learner_memory_port: LearnerMemoryQueryPort = Depends(get_evaluation_learner_memory_port),
    ai_usage_port: AIUsageQueryPort = Depends(get_evaluation_ai_usage_port),
) -> ComputeAdminAIQualityTelemetryUseCase:
    return ComputeAdminAIQualityTelemetryUseCase(
        planning_telemetry_port=planning_telemetry_port,
        execution_telemetry_port=execution_telemetry_port,
        evaluation_telemetry_repo=evaluation_telemetry_repo,
        learner_memory_port=learner_memory_port,
        ai_usage_port=ai_usage_port,
    )
