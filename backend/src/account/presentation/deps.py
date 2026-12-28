from collections.abc import AsyncGenerator
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from src.account.application.ports.admin_dashboard_port import AdminDashboardRepositoryPort
from src.account.application.ports.auth_ports import (
    EmailServicePort,
    GoogleAuthPort,
    OtpRepositoryPort,
    RefreshTokenRepositoryPort,
    TokenProviderPort,
)
from src.account.application.ports.availability_repository_port import (
    AvailabilityRepositoryPort,
)
from src.account.application.ports.calendar_connection_repository_port import (
    CalendarConnectionRepositoryPort,
)
from src.account.application.ports.learner_memory_repository_port import (
    LearnerMemoryRepositoryPort,
)
from src.account.application.ports.learner_profile_repository_port import (
    LearnerProfileRepositoryPort,
)
from src.account.application.ports.notification_repository_port import (
    NotificationRepositoryPort,
)
from src.account.application.ports.oauth_state_store_port import (
    OAuthStateStorePort,
)
from src.account.application.ports.payment_ports import (
    PaymentGatewayRegistryPort,
    PaymentTransactionRepositoryPort,
)
from src.account.application.ports.user_consent_repository_port import UserConsentRepositoryPort
from src.account.application.ports.user_repository_port import (
    UserRepositoryPort,
)
from src.account.application.ports.webcal_token_repository_port import (
    WebcalTokenRepositoryPort,
)
from src.account.application.use_cases.admin_dashboard import (
    AdminAcknowledgeAIErrorsUseCase,
    AdminGetOperationsDashboardUseCase,
)
from src.account.application.use_cases.admin_outbox import AdminInspectOutboxUseCase
from src.account.application.use_cases.admin_plans import (
    AdminUpdateBillingCatalogUseCase,
    BillingCatalogPort,
)
from src.account.application.use_cases.admin_users import (
    AdminChangeUserTierUseCase,
    AdminGetUserDetailUseCase,
    AdminListUsersUseCase,
    AdminRevealUserPiiUseCase,
    AdminSetUserLockUseCase,
    AdminUpdateUserQuotaUseCase,
)
from src.account.application.use_cases.auth.google_auth_use_case import (
    GoogleAuthUseCase,
)
from src.account.application.use_cases.auth.login_use_case import (
    LoginUseCase,
)
from src.account.application.use_cases.auth.password_reset_otp_use_case import (
    ConfirmPasswordResetUseCase,
    RequestPasswordResetOtpUseCase,
    VerifyPasswordResetOtpUseCase,
)
from src.account.application.use_cases.auth.refresh_token_use_case import (
    RefreshTokenUseCase,
)
from src.account.application.use_cases.auth.register_otp_use_case import (
    RequestRegisterOtpUseCase,
    ResendRegisterOtpUseCase,
    VerifyRegisterOtpUseCase,
)
from src.account.application.use_cases.auth.register_use_case import (
    RegisterUseCase,
)
from src.account.application.use_cases.availability.get_availability_use_case import (
    GetAvailabilityUseCase,
)
from src.account.application.use_cases.availability.update_availability_use_case import (
    UpdateAvailabilityUseCase,
)
from src.account.application.use_cases.billing import (
    CancelBillingTransactionUseCase,
    CreateBillingCheckoutUseCase,
    GetBillingTransactionUseCase,
    ListBillingTransactionsUseCase,
    SettlePaymentTransactionUseCase,
)
from src.account.application.use_cases.billing_lifecycle import (
    AdminGatewayReconcileUseCase,
    AdminListBillingTransactionsUseCase,
    AdminReconcilePaymentUseCase,
    DowngradeExpiredPremiumUsersUseCase,
    ExpirePendingPaymentsUseCase,
    ResetMonthlyAIQuotaUseCase,
)
from src.account.application.use_cases.calendar import (
    DisconnectGoogleCalendarUseCase,
    ExportUserCalendarIcsUseCase,
    GetCalendarConnectionStatusUseCase,
    GetWebcalIcsFeedUseCase,
    GetWebcalStatusUseCase,
    HandleGoogleCalendarOAuthCallbackUseCase,
    InitiateGoogleCalendarAuthUseCase,
    ProcessGoogleCalendarWebhookUseCase,
    ReconcileCalendarConnectionsUseCase,
    RenewExpiringCalendarWebhooksUseCase,
    RevokeWebcalTokenUseCase,
    RotateWebcalTokenUseCase,
    SyncScheduleBlocksToGoogleUseCase,
)
from src.account.application.use_cases.expire_stale_quota_reservations import (
    ExpireStaleQuotaReservationsUseCase,
)
from src.account.application.use_cases.learner_memory import (
    ListConceptMasteriesUseCase,
    ListLearnerMemoryUseCase,
    ResetLearnerMemoryUseCase,
    UpdateLearnerMemoryUseCase,
)
from src.account.application.use_cases.notifications import (
    ListNotificationsUseCase,
    MarkAllNotificationsReadUseCase,
    MarkNotificationReadUseCase,
)
from src.account.application.use_cases.profile import (
    ChangePasswordUseCase,
    ExportAccountDataUseCase,
    GetProfileUseCase,
    GetQuotaUseCase,
    UpdateProfileUseCase,
)
from src.account.application.use_cases.profile.delete_account_use_case import (
    DeleteAccountUseCase,
)
from src.account.application.use_cases.profile.privacy_use_cases import (
    AcceptConsentsUseCase,
    GetPrivacySettingsUseCase,
    PurgeAiMemoryUseCase,
    RequestDeleteAccountOtpUseCase,
    UpdatePrivacySettingsUseCase,
)
from src.account.domain.exceptions.auth_exceptions import (
    InvalidTokenError,
    TokenExpiredError,
)
from src.account.domain.ports.calendar_provider_port import (
    CalendarProviderError,
    CalendarProviderPort,
)
from src.account.infrastructure.adapters.google_calendar_adapter import (
    GoogleCalendarAdapter,
)
from src.account.infrastructure.adapters.learner_profile_query_adapter import (
    LearnerProfileQueryAdapter,
)
from src.account.infrastructure.adapters.payment_gateway_registry import (
    ConfiguredPaymentGatewayRegistry,
)
from src.account.infrastructure.adapters.payos_payment_adapter import PayOSPaymentAdapter
from src.account.infrastructure.adapters.quota_facade_adapter import (
    QuotaFacadeAdapter,
)
from src.account.infrastructure.caching.oauth_state_store import RedisOAuthStateStore
from src.account.infrastructure.caching.otp_repository import OtpRepository
from src.account.infrastructure.caching.redis_client import RefreshTokenRepository
from src.account.infrastructure.orm.user_orm import UserORM
from src.account.infrastructure.repositories.admin_dashboard_repository import (
    SqlAlchemyAdminDashboardRepository,
)
from src.account.infrastructure.repositories.admin_outbox_repository import (
    SqlAlchemyAdminOutboxRepository,
)
from src.account.infrastructure.repositories.availability_repository import (
    SqlAlchemyAvailabilityRepository,
)
from src.account.infrastructure.repositories.billing_catalog_repository import (
    SqlAlchemyBillingCatalogRepository,
)
from src.account.infrastructure.repositories.calendar_connection_repository import (
    SqlAlchemyCalendarConnectionRepository,
)
from src.account.infrastructure.repositories.learner_memory_repository import (
    SqlAlchemyLearnerMemoryRepository,
)
from src.account.infrastructure.repositories.learner_profile_repository import (
    SqlAlchemyLearnerProfileRepository,
)
from src.account.infrastructure.repositories.notification_repository import (
    SqlAlchemyNotificationRepository,
)
from src.account.infrastructure.repositories.payment_transaction_repository import (
    SqlAlchemyPaymentTransactionRepository,
)
from src.account.infrastructure.repositories.user_consent_repository import (
    SqlAlchemyUserConsentRepository,
)
from src.account.infrastructure.repositories.user_repository import (
    SqlAlchemyUserRepository,
)
from src.account.infrastructure.repositories.webcal_token_repository import (
    SqlAlchemyWebcalTokenRepository,
)
from src.account.infrastructure.security.google_auth_service import (
    google_auth_service,
)
from src.account.infrastructure.security.jwt_token_provider import (
    JwtTokenProvider,
)
from src.account.presentation.tasks import (
    dispatch_otp_email,
    dispatch_password_changed_email,
    dispatch_welcome_email,
)
from src.account.public_api import LearnerProfileQueryPort, QuotaFacadePort
from src.execution.public_api import (
    ExecutionDashboardQueryPort,
    create_execution_dashboard_query_port,
)
from src.planning.public_api import (
    PlanningExecutionBridgePort,
    ScheduleBlockSyncPort,
    create_active_roadmap_count_query_port,
    create_planning_execution_bridge,
    create_schedule_block_sync_port,
)
from src.shared_kernel.application.ai_provider_config import (
    RollbackAIProviderConfig,
    UpdateAIProviderConfig,
)
from src.shared_kernel.application.audit import AuditLogRepositoryPort, emit_audit_event
from src.shared_kernel.application.event_bus import OutboxRepositoryPort
from src.shared_kernel.application.uow import AsyncUnitOfWork
from src.shared_kernel.config import get_settings, resolve_billing_capabilities
from src.shared_kernel.infrastructure.audit.repository import SqlAlchemyAuditLogRepository
from src.shared_kernel.infrastructure.database.session import get_async_session
from src.shared_kernel.infrastructure.database.sqlalchemy_uow import (
    SqlAlchemyUnitOfWork,
)
from src.shared_kernel.infrastructure.external_ai.provider_config_repository import (
    SqlAlchemyAIConfigRepository,
)
from src.shared_kernel.infrastructure.outbox.repository import SqlAlchemyOutboxRepository
from src.shared_kernel.infrastructure.security.encryption import decrypt_token
from src.shared_kernel.infrastructure.workflow.retention import scrub_workflow_data_for_user

security_bearer = HTTPBearer(auto_error=False)


class TaskiqEmailServiceAdapter:
    """Adapts email dispatch with Taskiq worker + immediate inline fallback."""

    async def send_otp_email(self, to_email: str, otp_code: str, purpose: str) -> None:
        await dispatch_otp_email(to_email=to_email, otp_code=otp_code, purpose=purpose)

    async def send_overdue_alert_email(
        self,
        to_email: str,
        overdue_task_titles: list[str],
        remaining_reschedule_budget: int,
    ) -> None:
        from src.account.infrastructure.email.email_service import EmailService

        await EmailService.send_overdue_alert_email(
            to_email=to_email,
            overdue_task_titles=overdue_task_titles,
            remaining_reschedule_budget=remaining_reschedule_budget,
        )

    async def send_welcome_email(self, to_email: str, full_name: str) -> None:
        await dispatch_welcome_email(to_email=to_email, full_name=full_name)

    async def send_password_changed_email(
        self,
        to_email: str,
        full_name: str,
        changed_at_display: str,
    ) -> None:
        await dispatch_password_changed_email(
            to_email=to_email,
            full_name=full_name,
            changed_at_display=changed_at_display,
        )


# --- Database & Unit of Work Dependencies ---
async def get_account_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Composition root dependency for Account Bounded Context."""
    async for session in get_async_session():
        yield session


def get_account_uow(
    session: AsyncSession = Depends(get_account_db_session),
) -> AsyncUnitOfWork:
    return SqlAlchemyUnitOfWork(session)


# --- Port Adapter Providers ---
def get_ai_config_repository(
    session: AsyncSession = Depends(get_account_db_session),
) -> SqlAlchemyAIConfigRepository:
    return SqlAlchemyAIConfigRepository(session, get_settings().fernet_key)


def get_update_ai_config_use_case(
    repository: SqlAlchemyAIConfigRepository = Depends(get_ai_config_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> UpdateAIProviderConfig:
    return UpdateAIProviderConfig(repository, uow)


def get_rollback_ai_config_use_case(
    repository: SqlAlchemyAIConfigRepository = Depends(get_ai_config_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> RollbackAIProviderConfig:
    return RollbackAIProviderConfig(repository, uow)


def get_user_repository(
    session: AsyncSession = Depends(get_account_db_session),
) -> UserRepositoryPort:
    return SqlAlchemyUserRepository(session)


def get_token_provider() -> TokenProviderPort:
    return JwtTokenProvider()


def get_refresh_token_repository() -> RefreshTokenRepositoryPort:
    return RefreshTokenRepository()


def get_otp_repository() -> OtpRepositoryPort:
    return OtpRepository()


def get_email_service() -> EmailServicePort:
    return TaskiqEmailServiceAdapter()


def get_google_auth_service() -> GoogleAuthPort:
    return google_auth_service


# --- Current User & Auth Dependency ---
async def get_current_user(
    request: Request,
    bearer: HTTPAuthorizationCredentials | None = Depends(security_bearer),
    session: AsyncSession = Depends(get_account_db_session),
) -> UserORM:
    """Extract and validate current authenticated user via JWT header or HttpOnly cookie."""
    token: str | None = None

    # Priority 1: Authorization Header (Bearer token)
    if bearer and bearer.credentials:
        token = bearer.credentials
    # Priority 2: Cookie fallback (ADR-008 SameSite Cookie)
    elif "access_token" in request.cookies:
        token = request.cookies.get("access_token")

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Vui lòng đăng nhập để tiếp tục.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = JwtTokenProvider.decode_access_token(token)
        user_id_str = payload.get("sub")
        if not user_id_str:
            raise InvalidTokenError("Phiên đăng nhập thiếu thông tin định danh.")
        user_id = UUID(user_id_str)
    except TokenExpiredError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Phiên đăng nhập đã hết hạn. Vui lòng làm mới phiên hoặc đăng nhập lại.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except (InvalidTokenError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Phiên đăng nhập không hợp lệ.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user_repo = SqlAlchemyUserRepository(session)
    user = await user_repo.find_by_id(user_id)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Tài khoản gắn với phiên đăng nhập này không còn tồn tại.",
        )

    if user.role == "LOCKED" or user.is_locked:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản của bạn đã bị khóa hoặc tạm ngừng.",
        )

    return user


def get_current_learner_id(
    current_user: UserORM = Depends(get_current_user),
) -> UUID:
    """Extract authenticated learner UUID from JWT session."""
    return current_user.id


async def get_current_admin_user(
    request: Request,
    current_user: UserORM = Depends(get_current_user),
) -> UserORM:
    """Require authenticated user with ADMIN role (ADR-008)."""
    if not current_user.is_admin():
        emit_audit_event(
            "security.admin_access_denied",
            actor_id=str(current_user.id),
            outcome="DENIED",
            path=request.url.path,
            method=request.method,
            client_ip=request.client.host if request.client else None,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Yêu cầu quyền quản trị viên để truy cập tính năng này.",
        )
    return current_user


# --- Use Case Dependencies ---
def get_login_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    token_provider: TokenProviderPort = Depends(get_token_provider),
    refresh_token_repo: RefreshTokenRepositoryPort = Depends(get_refresh_token_repository),
) -> LoginUseCase:
    return LoginUseCase(
        user_repo=user_repo,
        token_provider=token_provider,
        refresh_token_repo=refresh_token_repo,
    )


def get_google_auth_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    auth_service: GoogleAuthPort = Depends(get_google_auth_service),
    token_provider: TokenProviderPort = Depends(get_token_provider),
    refresh_token_repo: RefreshTokenRepositoryPort = Depends(get_refresh_token_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
    email_service: EmailServicePort = Depends(get_email_service),
) -> GoogleAuthUseCase:
    return GoogleAuthUseCase(
        user_repo=user_repo,
        auth_service=auth_service,
        token_provider=token_provider,
        refresh_token_repo=refresh_token_repo,
        uow=uow,
        email_service=email_service,
    )


def get_register_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    token_provider: TokenProviderPort = Depends(get_token_provider),
    refresh_token_repo: RefreshTokenRepositoryPort = Depends(get_refresh_token_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
    email_service: EmailServicePort = Depends(get_email_service),
) -> RegisterUseCase:
    return RegisterUseCase(
        user_repo=user_repo,
        token_provider=token_provider,
        refresh_token_repo=refresh_token_repo,
        uow=uow,
        email_service=email_service,
    )


def get_request_register_otp_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    otp_repo: OtpRepositoryPort = Depends(get_otp_repository),
    email_service: EmailServicePort = Depends(get_email_service),
) -> RequestRegisterOtpUseCase:
    return RequestRegisterOtpUseCase(
        user_repo=user_repo,
        otp_repo=otp_repo,
        email_service=email_service,
    )


def get_resend_register_otp_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    otp_repo: OtpRepositoryPort = Depends(get_otp_repository),
    email_service: EmailServicePort = Depends(get_email_service),
) -> ResendRegisterOtpUseCase:
    return ResendRegisterOtpUseCase(
        user_repo=user_repo,
        otp_repo=otp_repo,
        email_service=email_service,
    )


def get_user_consent_repository(
    session: AsyncSession = Depends(get_account_db_session),
) -> UserConsentRepositoryPort:
    return SqlAlchemyUserConsentRepository(session)


def get_audit_log_repository(
    session: AsyncSession = Depends(get_account_db_session),
) -> AuditLogRepositoryPort:
    return SqlAlchemyAuditLogRepository(session)


def get_verify_register_otp_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    otp_repo: OtpRepositoryPort = Depends(get_otp_repository),
    token_provider: TokenProviderPort = Depends(get_token_provider),
    refresh_token_repo: RefreshTokenRepositoryPort = Depends(get_refresh_token_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
    email_service: EmailServicePort = Depends(get_email_service),
    consent_repo: UserConsentRepositoryPort = Depends(get_user_consent_repository),
) -> VerifyRegisterOtpUseCase:
    return VerifyRegisterOtpUseCase(
        user_repo=user_repo,
        otp_repo=otp_repo,
        token_provider=token_provider,
        refresh_token_repo=refresh_token_repo,
        uow=uow,
        email_service=email_service,
        consent_repo=consent_repo,
    )


def get_request_password_reset_otp_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    otp_repo: OtpRepositoryPort = Depends(get_otp_repository),
    email_service: EmailServicePort = Depends(get_email_service),
) -> RequestPasswordResetOtpUseCase:
    return RequestPasswordResetOtpUseCase(
        user_repo=user_repo,
        otp_repo=otp_repo,
        email_service=email_service,
    )


def get_verify_password_reset_otp_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    otp_repo: OtpRepositoryPort = Depends(get_otp_repository),
) -> VerifyPasswordResetOtpUseCase:
    return VerifyPasswordResetOtpUseCase(
        user_repo=user_repo,
        otp_repo=otp_repo,
    )


def get_confirm_password_reset_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    otp_repo: OtpRepositoryPort = Depends(get_otp_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
    refresh_token_repo: RefreshTokenRepositoryPort = Depends(get_refresh_token_repository),
    email_service: EmailServicePort = Depends(get_email_service),
) -> ConfirmPasswordResetUseCase:
    return ConfirmPasswordResetUseCase(
        user_repo=user_repo,
        otp_repo=otp_repo,
        uow=uow,
        refresh_token_repo=refresh_token_repo,
        email_service=email_service,
    )


def get_refresh_token_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    token_provider: TokenProviderPort = Depends(get_token_provider),
    refresh_token_repo: RefreshTokenRepositoryPort = Depends(get_refresh_token_repository),
) -> RefreshTokenUseCase:
    return RefreshTokenUseCase(
        user_repo=user_repo,
        token_provider=token_provider,
        refresh_token_repo=refresh_token_repo,
    )


# --- Availability Dependencies ---
def get_availability_repository(
    session: AsyncSession = Depends(get_account_db_session),
) -> AvailabilityRepositoryPort:
    return SqlAlchemyAvailabilityRepository(session)


def get_get_availability_use_case(
    repository: AvailabilityRepositoryPort = Depends(get_availability_repository),
) -> GetAvailabilityUseCase:
    return GetAvailabilityUseCase(repository=repository)


def get_update_availability_use_case(
    repository: AvailabilityRepositoryPort = Depends(get_availability_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> UpdateAvailabilityUseCase:
    return UpdateAvailabilityUseCase(repository=repository, uow=uow)


def get_learner_memory_repository(
    session: AsyncSession = Depends(get_account_db_session),
) -> LearnerMemoryRepositoryPort:
    return SqlAlchemyLearnerMemoryRepository(session)


def get_list_learner_memory_use_case(
    repository: LearnerMemoryRepositoryPort = Depends(get_learner_memory_repository),
) -> ListLearnerMemoryUseCase:
    return ListLearnerMemoryUseCase(repository)


def get_update_learner_memory_use_case(
    repository: LearnerMemoryRepositoryPort = Depends(get_learner_memory_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> UpdateLearnerMemoryUseCase:
    return UpdateLearnerMemoryUseCase(repository, uow)


def get_reset_learner_memory_use_case(
    repository: LearnerMemoryRepositoryPort = Depends(get_learner_memory_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> ResetLearnerMemoryUseCase:
    return ResetLearnerMemoryUseCase(repository, uow)


# --- Cross-Context Port Providers (Quota & Learner Profile) ---
def get_quota_facade(
    session: AsyncSession = Depends(get_account_db_session),
) -> QuotaFacadePort:
    return QuotaFacadeAdapter(session=session)


def build_expire_stale_quota_reservations_use_case(
    session: AsyncSession,
) -> ExpireStaleQuotaReservationsUseCase:
    return ExpireStaleQuotaReservationsUseCase(get_quota_facade(session), get_account_uow(session))


def get_learner_profile_query_port(
    session: AsyncSession = Depends(get_account_db_session),
) -> LearnerProfileQueryPort:
    return LearnerProfileQueryAdapter(session=session)


# --- Calendar Integration Dependencies (UC-17) ---
def get_calendar_connection_repository(
    session: AsyncSession = Depends(get_account_db_session),
) -> CalendarConnectionRepositoryPort:
    return SqlAlchemyCalendarConnectionRepository(session)


def get_calendar_provider() -> CalendarProviderPort:
    settings = get_settings()
    provider_name = settings.calendar_provider.strip().lower()
    if provider_name not in ("google", "google_calendar"):
        raise CalendarProviderError(
            "Nhà cung cấp lịch được cấu hình hiện chưa được hỗ trợ.",
            code="CALENDAR_PROVIDER_NOT_CONFIGURED",
        )
    if not settings.google_client_id.strip() or not settings.google_client_secret.strip():
        raise CalendarProviderError(
            "Tính năng đồng bộ Google Calendar chưa được cấu hình trên hệ thống.",
            code="CALENDAR_OAUTH_NOT_CONFIGURED",
        )
    return GoogleCalendarAdapter(settings=settings)


def get_oauth_state_store() -> OAuthStateStorePort:
    return RedisOAuthStateStore()


def get_initiate_google_calendar_auth_use_case(
    state_store: OAuthStateStorePort = Depends(get_oauth_state_store),
) -> InitiateGoogleCalendarAuthUseCase:
    settings = get_settings()
    return InitiateGoogleCalendarAuthUseCase(
        state_store=state_store,
        secret_key=settings.secret_key,
        settings=settings,
    )


def get_handle_google_calendar_oauth_callback_use_case(
    repo: CalendarConnectionRepositoryPort = Depends(get_calendar_connection_repository),
    provider: CalendarProviderPort = Depends(get_calendar_provider),
    state_store: OAuthStateStorePort = Depends(get_oauth_state_store),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> HandleGoogleCalendarOAuthCallbackUseCase:
    settings = get_settings()
    return HandleGoogleCalendarOAuthCallbackUseCase(
        repository=repo,
        calendar_provider=provider,
        state_store=state_store,
        secret_key=settings.secret_key,
        settings=settings,
        uow=uow,
    )


def get_get_calendar_connection_status_use_case(
    repo: CalendarConnectionRepositoryPort = Depends(get_calendar_connection_repository),
) -> GetCalendarConnectionStatusUseCase:
    return GetCalendarConnectionStatusUseCase(repository=repo)


def get_disconnect_google_calendar_use_case(
    repo: CalendarConnectionRepositoryPort = Depends(get_calendar_connection_repository),
    provider: CalendarProviderPort = Depends(get_calendar_provider),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> DisconnectGoogleCalendarUseCase:
    return DisconnectGoogleCalendarUseCase(
        repository=repo,
        calendar_provider=provider,
        uow=uow,
    )


def get_schedule_block_sync_port_dep(
    session: AsyncSession = Depends(get_async_session),
) -> ScheduleBlockSyncPort:
    return create_schedule_block_sync_port(session)


def get_sync_schedule_blocks_use_case(
    repo: CalendarConnectionRepositoryPort = Depends(get_calendar_connection_repository),
    provider: CalendarProviderPort = Depends(get_calendar_provider),
    block_port: ScheduleBlockSyncPort = Depends(get_schedule_block_sync_port_dep),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> SyncScheduleBlocksToGoogleUseCase:
    return SyncScheduleBlocksToGoogleUseCase(
        repository=repo,
        calendar_provider=provider,
        schedule_block_port=block_port,
        uow=uow,
    )


def get_notification_repository(
    session: AsyncSession = Depends(get_account_db_session),
) -> NotificationRepositoryPort:
    return SqlAlchemyNotificationRepository(session)


def get_process_google_calendar_webhook_use_case(
    repo: CalendarConnectionRepositoryPort = Depends(get_calendar_connection_repository),
    provider: CalendarProviderPort = Depends(get_calendar_provider),
    block_port: ScheduleBlockSyncPort = Depends(get_schedule_block_sync_port_dep),
    notification_repo: NotificationRepositoryPort = Depends(get_notification_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> ProcessGoogleCalendarWebhookUseCase:
    return ProcessGoogleCalendarWebhookUseCase(
        repository=repo,
        notification_repo=notification_repo,
        calendar_provider=provider,
        schedule_block_port=block_port,
        uow=uow,
    )


def get_renew_expiring_calendar_webhooks_use_case(
    repo: CalendarConnectionRepositoryPort = Depends(get_calendar_connection_repository),
    provider: CalendarProviderPort = Depends(get_calendar_provider),
    notification_repo: NotificationRepositoryPort = Depends(get_notification_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> RenewExpiringCalendarWebhooksUseCase:
    return RenewExpiringCalendarWebhooksUseCase(
        repository=repo,
        notification_repo=notification_repo,
        calendar_provider=provider,
        uow=uow,
    )


def get_reconcile_calendar_connections_use_case(
    repo: CalendarConnectionRepositoryPort = Depends(get_calendar_connection_repository),
    process_webhook_uc: ProcessGoogleCalendarWebhookUseCase = Depends(
        get_process_google_calendar_webhook_use_case
    ),
    renew_webhooks_uc: RenewExpiringCalendarWebhooksUseCase = Depends(
        get_renew_expiring_calendar_webhooks_use_case
    ),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> ReconcileCalendarConnectionsUseCase:
    return ReconcileCalendarConnectionsUseCase(
        repository=repo,
        process_webhook_use_case=process_webhook_uc,
        renew_webhooks_use_case=renew_webhooks_uc,
        uow=uow,
    )


# --- Profile, Quota & Password Dependencies ---
def get_learner_profile_repository(
    session: AsyncSession = Depends(get_account_db_session),
) -> LearnerProfileRepositoryPort:
    return SqlAlchemyLearnerProfileRepository(session)


def get_update_profile_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
    learner_profile_repo: LearnerProfileRepositoryPort = Depends(get_learner_profile_repository),
) -> UpdateProfileUseCase:
    return UpdateProfileUseCase(
        user_repo=user_repo,
        uow=uow,
        learner_profile_repo=learner_profile_repo,
    )


def get_get_profile_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    learner_profile_repo: LearnerProfileRepositoryPort = Depends(get_learner_profile_repository),
) -> GetProfileUseCase:
    return GetProfileUseCase(
        user_repo=user_repo,
        learner_profile_repo=learner_profile_repo,
    )


def get_get_quota_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> GetQuotaUseCase:
    return GetQuotaUseCase(user_repo=user_repo, uow=uow)


def get_change_password_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
    refresh_token_repo: RefreshTokenRepositoryPort = Depends(get_refresh_token_repository),
    email_service: EmailServicePort = Depends(get_email_service),
) -> ChangePasswordUseCase:
    return ChangePasswordUseCase(
        user_repo=user_repo,
        uow=uow,
        refresh_token_repo=refresh_token_repo,
        email_service=email_service,
    )


# --- WebCal Dependencies ---
def get_webcal_token_repository(
    session: AsyncSession = Depends(get_account_db_session),
) -> WebcalTokenRepositoryPort:
    return SqlAlchemyWebcalTokenRepository(session)


def get_account_planning_execution_bridge(
    session: AsyncSession = Depends(get_account_db_session),
) -> PlanningExecutionBridgePort:
    return create_planning_execution_bridge(session)


def get_webcal_status_use_case(
    repo: WebcalTokenRepositoryPort = Depends(get_webcal_token_repository),
) -> GetWebcalStatusUseCase:
    return GetWebcalStatusUseCase(repository=repo)


def get_rotate_webcal_token_use_case(
    repo: WebcalTokenRepositoryPort = Depends(get_webcal_token_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> RotateWebcalTokenUseCase:
    settings = get_settings()
    return RotateWebcalTokenUseCase(
        repository=repo,
        uow=uow,
        public_base_url=settings.frontend_url,
    )


def get_revoke_webcal_token_use_case(
    repo: WebcalTokenRepositoryPort = Depends(get_webcal_token_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> RevokeWebcalTokenUseCase:
    return RevokeWebcalTokenUseCase(repository=repo, uow=uow)


def get_webcal_ics_feed_use_case(
    repo: WebcalTokenRepositoryPort = Depends(get_webcal_token_repository),
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    planning_bridge: PlanningExecutionBridgePort = Depends(get_account_planning_execution_bridge),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> GetWebcalIcsFeedUseCase:
    return GetWebcalIcsFeedUseCase(
        repository=repo,
        user_repo=user_repo,
        planning_bridge=planning_bridge,
        uow=uow,
    )


def get_export_user_calendar_ics_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    planning_bridge: PlanningExecutionBridgePort = Depends(get_account_planning_execution_bridge),
) -> ExportUserCalendarIcsUseCase:
    return ExportUserCalendarIcsUseCase(
        user_repo=user_repo,
        planning_bridge=planning_bridge,
    )


def get_list_concept_masteries_use_case(
    repository: LearnerMemoryRepositoryPort = Depends(get_learner_memory_repository),
    planning_bridge: PlanningExecutionBridgePort = Depends(get_account_planning_execution_bridge),
) -> ListConceptMasteriesUseCase:
    return ListConceptMasteriesUseCase(
        repository=repository,
        planning_bridge=planning_bridge,
    )


def get_account_execution_dashboard_port(
    session: AsyncSession = Depends(get_account_db_session),
) -> ExecutionDashboardQueryPort:
    return create_execution_dashboard_query_port(session)


def get_export_account_data_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    learner_profile_repo: LearnerProfileRepositoryPort = Depends(get_learner_profile_repository),
    learner_memory_repo: LearnerMemoryRepositoryPort = Depends(get_learner_memory_repository),
    availability_repo: AvailabilityRepositoryPort = Depends(get_availability_repository),
    planning_bridge: PlanningExecutionBridgePort = Depends(get_account_planning_execution_bridge),
    execution_dashboard_port: ExecutionDashboardQueryPort = Depends(
        get_account_execution_dashboard_port
    ),
    consent_repo: UserConsentRepositoryPort = Depends(get_user_consent_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
    audit_log_repo: AuditLogRepositoryPort = Depends(get_audit_log_repository),
) -> ExportAccountDataUseCase:
    return ExportAccountDataUseCase(
        user_repo=user_repo,
        learner_profile_repo=learner_profile_repo,
        learner_memory_repo=learner_memory_repo,
        availability_repo=availability_repo,
        planning_bridge=planning_bridge,
        execution_dashboard_port=execution_dashboard_port,
        uow=uow,
        audit_log_repo=audit_log_repo,
        consent_repo=consent_repo,
    )


def get_privacy_settings_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    consent_repo: UserConsentRepositoryPort = Depends(get_user_consent_repository),
) -> GetPrivacySettingsUseCase:
    return GetPrivacySettingsUseCase(user_repo=user_repo, consent_repo=consent_repo)


def get_update_privacy_settings_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    consent_repo: UserConsentRepositoryPort = Depends(get_user_consent_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
    audit_log_repo: AuditLogRepositoryPort = Depends(get_audit_log_repository),
) -> UpdatePrivacySettingsUseCase:
    return UpdatePrivacySettingsUseCase(
        user_repo=user_repo,
        consent_repo=consent_repo,
        uow=uow,
        audit_log_repo=audit_log_repo,
    )


def get_accept_consents_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    consent_repo: UserConsentRepositoryPort = Depends(get_user_consent_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
    audit_log_repo: AuditLogRepositoryPort = Depends(get_audit_log_repository),
) -> AcceptConsentsUseCase:
    return AcceptConsentsUseCase(
        user_repo=user_repo,
        consent_repo=consent_repo,
        uow=uow,
        audit_log_repo=audit_log_repo,
    )


def get_purge_ai_memory_use_case(
    learner_memory_repo: LearnerMemoryRepositoryPort = Depends(get_learner_memory_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
    audit_log_repo: AuditLogRepositoryPort = Depends(get_audit_log_repository),
) -> PurgeAiMemoryUseCase:
    return PurgeAiMemoryUseCase(
        learner_memory_repo=learner_memory_repo,
        uow=uow,
        audit_log_repo=audit_log_repo,
    )


def get_request_delete_account_otp_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    otp_repo: OtpRepositoryPort = Depends(get_otp_repository),
    email_service: EmailServicePort = Depends(get_email_service),
) -> RequestDeleteAccountOtpUseCase:
    return RequestDeleteAccountOtpUseCase(
        user_repo=user_repo,
        otp_repo=otp_repo,
        email_service=email_service,
    )


# --- Notification Center Dependencies ---
def get_list_notifications_use_case(
    repo: NotificationRepositoryPort = Depends(get_notification_repository),
) -> ListNotificationsUseCase:
    return ListNotificationsUseCase(notification_repo=repo)


def get_mark_notification_read_use_case(
    repo: NotificationRepositoryPort = Depends(get_notification_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> MarkNotificationReadUseCase:
    return MarkNotificationReadUseCase(notification_repo=repo, uow=uow)


def get_mark_all_notifications_read_use_case(
    repo: NotificationRepositoryPort = Depends(get_notification_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> MarkAllNotificationsReadUseCase:
    return MarkAllNotificationsReadUseCase(notification_repo=repo, uow=uow)


# --- Billing & Subscription Dependencies ---
def get_account_outbox_repository(
    session: AsyncSession = Depends(get_account_db_session),
) -> OutboxRepositoryPort:
    return SqlAlchemyOutboxRepository(session)


def get_payment_transaction_repository(
    session: AsyncSession = Depends(get_account_db_session),
) -> PaymentTransactionRepositoryPort:
    return SqlAlchemyPaymentTransactionRepository(session)


def get_payos_webhook_adapter() -> PayOSPaymentAdapter:
    return PayOSPaymentAdapter(get_settings())


def get_payment_gateway_registry() -> PaymentGatewayRegistryPort:
    return ConfiguredPaymentGatewayRegistry(settings=get_settings())


def get_billing_catalog_repository(
    session: AsyncSession = Depends(get_account_db_session),
) -> BillingCatalogPort:
    return SqlAlchemyBillingCatalogRepository(session)


def get_create_billing_checkout_use_case(
    catalog_repo: BillingCatalogPort = Depends(get_billing_catalog_repository),
    payment_repo: PaymentTransactionRepositoryPort = Depends(get_payment_transaction_repository),
    gateway_registry: PaymentGatewayRegistryPort = Depends(get_payment_gateway_registry),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> CreateBillingCheckoutUseCase:
    return CreateBillingCheckoutUseCase(
        payment_repo=payment_repo,
        gateway_registry=gateway_registry,
        uow=uow,
        settings=get_settings(),
        catalog_repo=catalog_repo,
    )


def get_list_billing_transactions_use_case(
    payment_repo: PaymentTransactionRepositoryPort = Depends(get_payment_transaction_repository),
) -> ListBillingTransactionsUseCase:
    return ListBillingTransactionsUseCase(payment_repo=payment_repo)


def get_get_billing_transaction_use_case(
    payment_repo: PaymentTransactionRepositoryPort = Depends(get_payment_transaction_repository),
) -> GetBillingTransactionUseCase:
    return GetBillingTransactionUseCase(payment_repo=payment_repo)


def get_cancel_billing_transaction_use_case(
    payment_repo: PaymentTransactionRepositoryPort = Depends(get_payment_transaction_repository),
    gateway_registry: PaymentGatewayRegistryPort = Depends(get_payment_gateway_registry),
    outbox_repo: OutboxRepositoryPort = Depends(get_account_outbox_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> CancelBillingTransactionUseCase:
    return CancelBillingTransactionUseCase(
        payment_repo=payment_repo,
        gateway_registry=gateway_registry,
        uow=uow,
        outbox_repo=outbox_repo,
    )


def get_settle_payment_transaction_use_case(
    payment_repo: PaymentTransactionRepositoryPort = Depends(get_payment_transaction_repository),
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    outbox_repo: OutboxRepositoryPort = Depends(get_account_outbox_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> SettlePaymentTransactionUseCase:
    return SettlePaymentTransactionUseCase(
        payment_repo=payment_repo,
        user_repo=user_repo,
        uow=uow,
        outbox_repo=outbox_repo,
    )


def get_expire_pending_payments_use_case(
    payment_repo: PaymentTransactionRepositoryPort = Depends(get_payment_transaction_repository),
    outbox_repo: OutboxRepositoryPort = Depends(get_account_outbox_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> ExpirePendingPaymentsUseCase:
    return ExpirePendingPaymentsUseCase(
        payment_repo=payment_repo,
        outbox_repo=outbox_repo,
        uow=uow,
    )


def get_reset_monthly_ai_quota_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> ResetMonthlyAIQuotaUseCase:
    return ResetMonthlyAIQuotaUseCase(user_repo=user_repo, uow=uow)


def get_downgrade_expired_premium_users_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    outbox_repo: OutboxRepositoryPort = Depends(get_account_outbox_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> DowngradeExpiredPremiumUsersUseCase:
    return DowngradeExpiredPremiumUsersUseCase(
        user_repo=user_repo,
        outbox_repo=outbox_repo,
        uow=uow,
    )


def get_admin_list_billing_transactions_use_case(
    payment_repo: PaymentTransactionRepositoryPort = Depends(get_payment_transaction_repository),
) -> AdminListBillingTransactionsUseCase:
    capabilities = resolve_billing_capabilities(get_settings())
    return AdminListBillingTransactionsUseCase(
        payment_repo=payment_repo,
        supported_methods=[m.method for m in capabilities.methods],
    )


def get_admin_gateway_reconcile_use_case(
    payment_repo: PaymentTransactionRepositoryPort = Depends(get_payment_transaction_repository),
    gateway_registry: PaymentGatewayRegistryPort = Depends(get_payment_gateway_registry),
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    outbox_repo: OutboxRepositoryPort = Depends(get_account_outbox_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> AdminGatewayReconcileUseCase:
    return AdminGatewayReconcileUseCase(
        payment_repo=payment_repo,
        gateway_registry=gateway_registry,
        settle_use_case=AdminReconcilePaymentUseCase(
            payment_repo=payment_repo, user_repo=user_repo, outbox_repo=outbox_repo, uow=uow
        ),
        outbox_repo=outbox_repo,
        uow=uow,
    )


def get_admin_reconcile_payment_use_case(
    payment_repo: PaymentTransactionRepositoryPort = Depends(get_payment_transaction_repository),
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    outbox_repo: OutboxRepositoryPort = Depends(get_account_outbox_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> AdminReconcilePaymentUseCase:
    return AdminReconcilePaymentUseCase(
        payment_repo=payment_repo,
        user_repo=user_repo,
        outbox_repo=outbox_repo,
        uow=uow,
    )


# --- Admin operations dashboard (UC-28) ---
def get_admin_dashboard_repository(
    session: AsyncSession = Depends(get_account_db_session),
) -> AdminDashboardRepositoryPort:
    return SqlAlchemyAdminDashboardRepository(session)


def get_admin_operations_dashboard_use_case(
    repo: AdminDashboardRepositoryPort = Depends(get_admin_dashboard_repository),
) -> AdminGetOperationsDashboardUseCase:
    return AdminGetOperationsDashboardUseCase(repo=repo)


# --- Admin user management (UC-26) ---
def get_admin_list_users_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    session: AsyncSession = Depends(get_account_db_session),
    audit_log_repo: AuditLogRepositoryPort = Depends(get_audit_log_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> AdminListUsersUseCase:
    return AdminListUsersUseCase(
        user_repo=user_repo,
        roadmap_counts=create_active_roadmap_count_query_port(session),
        audit_log_repo=audit_log_repo,
        uow=uow,
    )


def get_admin_reveal_user_pii_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    audit_log_repo: AuditLogRepositoryPort = Depends(get_audit_log_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> AdminRevealUserPiiUseCase:
    return AdminRevealUserPiiUseCase(
        user_repo=user_repo,
        audit_log_repo=audit_log_repo,
        uow=uow,
    )


def get_admin_get_user_detail_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    session: AsyncSession = Depends(get_account_db_session),
) -> AdminGetUserDetailUseCase:
    return AdminGetUserDetailUseCase(
        user_repo=user_repo,
        roadmap_counts=create_active_roadmap_count_query_port(session),
    )


def get_admin_set_user_lock_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    refresh_token_repo: RefreshTokenRepositoryPort = Depends(get_refresh_token_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
    session: AsyncSession = Depends(get_account_db_session),
) -> AdminSetUserLockUseCase:
    return AdminSetUserLockUseCase(
        user_repo=user_repo,
        refresh_token_repo=refresh_token_repo,
        uow=uow,
        roadmap_counts=create_active_roadmap_count_query_port(session),
    )


def get_admin_change_user_tier_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    outbox_repo: OutboxRepositoryPort = Depends(get_account_outbox_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
    session: AsyncSession = Depends(get_account_db_session),
) -> AdminChangeUserTierUseCase:
    return AdminChangeUserTierUseCase(
        user_repo=user_repo,
        outbox_repo=outbox_repo,
        uow=uow,
        roadmap_counts=create_active_roadmap_count_query_port(session),
    )


def get_admin_update_user_quota_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
    session: AsyncSession = Depends(get_account_db_session),
) -> AdminUpdateUserQuotaUseCase:
    return AdminUpdateUserQuotaUseCase(
        user_repo=user_repo,
        uow=uow,
        roadmap_counts=create_active_roadmap_count_query_port(session),
    )


def get_delete_account_use_case(
    user_repo: UserRepositoryPort = Depends(get_user_repository),
    payment_repo: PaymentTransactionRepositoryPort = Depends(get_payment_transaction_repository),
    refresh_token_repo: RefreshTokenRepositoryPort = Depends(get_refresh_token_repository),
    outbox_repo: OutboxRepositoryPort = Depends(get_account_outbox_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
    otp_repo: OtpRepositoryPort = Depends(get_otp_repository),
    consent_repo: UserConsentRepositoryPort = Depends(get_user_consent_repository),
    audit_log_repo: AuditLogRepositoryPort = Depends(get_audit_log_repository),
    session: AsyncSession = Depends(get_account_db_session),
) -> DeleteAccountUseCase:
    from src.account.infrastructure.adapters.google_calendar_adapter import GoogleCalendarAdapter

    async def _scrub_workflows(uid: UUID) -> int:
        return await scrub_workflow_data_for_user(session, uid)

    return DeleteAccountUseCase(
        user_repo=user_repo,
        payment_repo=payment_repo,
        refresh_token_repo=refresh_token_repo,
        outbox_repo=outbox_repo,
        uow=uow,
        otp_repo=otp_repo,
        consent_repo=consent_repo,
        audit_log_repo=audit_log_repo,
        oauth_token_revoker=GoogleCalendarAdapter(),
        token_decryptor=decrypt_token,
        scrub_workflows=_scrub_workflows,
    )


# Admin delivery inspection shares the account transaction session.
def get_admin_outbox_use_case(
    session: AsyncSession = Depends(get_account_db_session),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> AdminInspectOutboxUseCase:
    return AdminInspectOutboxUseCase(SqlAlchemyAdminOutboxRepository(session), uow)


def get_admin_update_catalog_use_case(
    repo: BillingCatalogPort = Depends(get_billing_catalog_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> AdminUpdateBillingCatalogUseCase:
    return AdminUpdateBillingCatalogUseCase(repo, uow)


def get_admin_acknowledge_ai_errors_use_case(
    repo: AdminDashboardRepositoryPort = Depends(get_admin_dashboard_repository),
    uow: AsyncUnitOfWork = Depends(get_account_uow),
) -> AdminAcknowledgeAIErrorsUseCase:
    return AdminAcknowledgeAIErrorsUseCase(repo, uow)
