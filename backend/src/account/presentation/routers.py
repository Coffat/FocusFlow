from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse

from src.account.application.dtos.availability import (
    AvailabilityResponseDTO,
    UpdateAvailabilityRequestDTO,
)
from src.account.application.dtos.export import AccountDataExportDTO
from src.account.application.dtos.learner_memory import (
    ConceptMasteryListResponseDTO,
    LearnerMemoryResponseDTO,
    ResetLearnerMemoryRequestDTO,
    UpdateLearnerMemoryRequestDTO,
)
from src.account.application.dtos.notifications import (
    MarkAllNotificationsReadResponseDTO,
    NotificationItemDTO,
    NotificationListResponseDTO,
)
from src.account.application.dtos.profile import (
    AcceptConsentsRequestDTO,
    AIQuotaResponseDTO,
    ChangePasswordRequestDTO,
    DeleteAccountRequestDTO,
    DeleteAiMemoryResponseDTO,
    PrivacySettingsResponseDTO,
    ProfileResponseDTO,
    UpdatePrivacySettingsRequestDTO,
    UpdateProfileRequestDTO,
)
from src.account.application.use_cases.availability.get_availability_use_case import (
    GetAvailabilityUseCase,
)
from src.account.application.use_cases.availability.update_availability_use_case import (
    UpdateAvailabilityUseCase,
)
from src.account.application.use_cases.learner_memory import (
    LearnerMemoryNotFoundError,
    ListConceptMasteriesUseCase,
    ListLearnerMemoryUseCase,
    ResetLearnerMemoryUseCase,
    UpdateLearnerMemoryUseCase,
)
from src.account.application.use_cases.notifications import (
    ListNotificationsUseCase,
    MarkAllNotificationsReadUseCase,
    MarkNotificationReadUseCase,
    NotificationNotFoundError,
)
from src.account.application.use_cases.profile import (
    ChangePasswordUseCase,
    ExportAccountDataUseCase,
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
from src.account.domain.exceptions.account_deletion import (
    AccountDeletionBlockedError,
    AccountDeletionError,
    AccountDeletionForbiddenError,
    AccountDeletionInvalidPasswordError,
    AccountDeletionNotFoundError,
)
from src.account.domain.exceptions.auth_exceptions import RateLimitError
from src.account.domain.exceptions.availability import AvailabilityDomainException
from src.account.domain.models.user_consent import hash_ip_address, truncate_user_agent
from src.account.infrastructure.orm.user_orm import UserORM
from src.account.presentation.auth_router import _clear_auth_cookies
from src.account.presentation.calendar_router import router as calendar_router
from src.account.presentation.deps import (
    get_accept_consents_use_case,
    get_change_password_use_case,
    get_current_admin_user,
    get_current_learner_id,
    get_delete_account_use_case,
    get_export_account_data_use_case,
    get_get_availability_use_case,
    get_get_quota_use_case,
    get_list_concept_masteries_use_case,
    get_list_learner_memory_use_case,
    get_list_notifications_use_case,
    get_mark_all_notifications_read_use_case,
    get_mark_notification_read_use_case,
    get_privacy_settings_use_case,
    get_purge_ai_memory_use_case,
    get_request_delete_account_otp_use_case,
    get_reset_learner_memory_use_case,
    get_update_availability_use_case,
    get_update_learner_memory_use_case,
    get_update_privacy_settings_use_case,
    get_update_profile_use_case,
)
from src.shared_kernel.infrastructure.security.rate_limiter import enforce_rate_limit

router = APIRouter(prefix="/api/v1/account", tags=["Account & Quota"])
account_router = router
availabilities_router = APIRouter(prefix="/api/v1/availabilities", tags=["Availabilities"])

__all__ = ["account_router", "availabilities_router", "calendar_router", "router"]


@router.get("/status")
async def get_account_context_status() -> dict[str, str]:
    """Bounded Context 1 health/status endpoint (UC-01..UC-05, UC-18)."""
    return {"context": "account", "status": "ready"}


@router.get(
    "/admin/status",
    status_code=status.HTTP_200_OK,
    summary="Get admin portal status (ADMIN role required)",
)
async def get_admin_status(
    _admin_user: UserORM = Depends(get_current_admin_user),
) -> dict[str, object]:
    """Role-enforced admin status endpoint (ADR-008)."""
    return {
        "enabled": True,
        "role": "ADMIN",
        "features": {
            "operations_dashboard": True,
            "user_quota_management": True,
            "billing_reconciliation": True,
            "ai_quality_telemetry": True,
            "ai_provider_config": True,
        },
        "message": (
            "Cổng quản trị đã kích hoạt Bảng điều khiển vận hành, Quản lý tài khoản & hạn ngạch, "
            "Đối soát thanh toán, Giám sát chất lượng AI và Cấu hình nhà cung cấp AI."
        ),
    }


@router.get(
    "/profile",
    response_model=ProfileResponseDTO,
    summary="Get current learner profile",
)
async def get_profile(
    user_id: UUID = Depends(get_current_learner_id),
    use_case: UpdateProfileUseCase = Depends(get_update_profile_use_case),
) -> ProfileResponseDTO:
    try:
        return await use_case.get_profile(user_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch(
    "/profile",
    response_model=ProfileResponseDTO,
    summary="Update current learner profile",
)
async def update_profile(
    request: UpdateProfileRequestDTO,
    user_id: UUID = Depends(get_current_learner_id),
    use_case: UpdateProfileUseCase = Depends(get_update_profile_use_case),
) -> ProfileResponseDTO:
    try:
        return await use_case.execute(user_id, request)
    except ValueError as exc:
        msg = str(exc)
        if "không tìm thấy" in msg.lower() or "not found" in msg.lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=msg) from exc
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=msg) from exc


@router.get(
    "/export",
    response_model=AccountDataExportDTO,
    status_code=status.HTTP_200_OK,
    summary="Export authenticated learner's personal data (GDPR Article 20)",
)
async def export_account_data(
    request: Request,
    user_id: UUID = Depends(get_current_learner_id),
    use_case: ExportAccountDataUseCase = Depends(get_export_account_data_use_case),
) -> AccountDataExportDTO:
    await enforce_rate_limit(request, "account_export_user", identifier=str(user_id))
    try:
        return await use_case.execute(user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get(
    "/quota",
    response_model=AIQuotaResponseDTO,
    summary="Get current learner AI quota status",
)
async def get_quota(
    user_id: UUID = Depends(get_current_learner_id),
    use_case: GetQuotaUseCase = Depends(get_get_quota_use_case),
) -> AIQuotaResponseDTO:
    try:
        return await use_case.execute(user_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/change-password",
    status_code=status.HTTP_200_OK,
    response_model=dict[str, str],
    summary="Change learner password and revoke active sessions",
)
async def change_password(
    request: ChangePasswordRequestDTO,
    user_id: UUID = Depends(get_current_learner_id),
    use_case: ChangePasswordUseCase = Depends(get_change_password_use_case),
) -> dict[str, str]:
    try:
        return await use_case.execute(user_id, request)
    except ValueError as exc:
        msg = str(exc)
        if "không tìm thấy" in msg.lower() or "not found" in msg.lower():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=msg) from exc
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg) from exc


@router.get(
    "/privacy",
    response_model=PrivacySettingsResponseDTO,
    status_code=status.HTTP_200_OK,
    summary="Get PDPL privacy settings and consent history",
)
async def get_privacy_settings(
    user_id: UUID = Depends(get_current_learner_id),
    use_case: GetPrivacySettingsUseCase = Depends(get_privacy_settings_use_case),
) -> PrivacySettingsResponseDTO:
    try:
        return await use_case.execute(user_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch(
    "/privacy",
    response_model=PrivacySettingsResponseDTO,
    status_code=status.HTTP_200_OK,
    summary="Update PDPL privacy preferences and append consent history",
)
async def update_privacy_settings(
    request: Request,
    payload: UpdatePrivacySettingsRequestDTO,
    user_id: UUID = Depends(get_current_learner_id),
    use_case: UpdatePrivacySettingsUseCase = Depends(get_update_privacy_settings_use_case),
) -> PrivacySettingsResponseDTO:
    client_ip = request.client.host if request.client is not None else None
    try:
        return await use_case.execute(
            user_id=user_id,
            request=payload,
            ip_hash=hash_ip_address(client_ip),
            user_agent=truncate_user_agent(request.headers.get("user-agent")),
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/privacy/consents",
    response_model=PrivacySettingsResponseDTO,
    status_code=status.HTTP_200_OK,
    summary="Accept required PDPL terms/privacy & age 16+ consents (e.g. Google SSO onboarding)",
)
async def accept_privacy_consents(
    request: Request,
    payload: AcceptConsentsRequestDTO,
    user_id: UUID = Depends(get_current_learner_id),
    use_case: AcceptConsentsUseCase = Depends(get_accept_consents_use_case),
) -> PrivacySettingsResponseDTO:
    client_ip = request.client.host if request.client is not None else None
    try:
        return await use_case.execute(
            user_id=user_id,
            request=payload,
            ip_hash=hash_ip_address(client_ip),
            user_agent=truncate_user_agent(request.headers.get("user-agent")),
        )
    except ValueError as exc:
        msg = str(exc)
        code = (
            status.HTTP_404_NOT_FOUND
            if "không tìm thấy" in msg.lower()
            else status.HTTP_422_UNPROCESSABLE_CONTENT
        )
        raise HTTPException(status_code=code, detail=msg) from exc


@router.delete(
    "/privacy/ai-memory",
    response_model=DeleteAiMemoryResponseDTO,
    status_code=status.HTTP_200_OK,
    summary="Immediately purge learner AI memory items and concept masteries (PDPL)",
)
async def purge_ai_memory(
    user_id: UUID = Depends(get_current_learner_id),
    use_case: PurgeAiMemoryUseCase = Depends(get_purge_ai_memory_use_case),
) -> DeleteAiMemoryResponseDTO:
    return await use_case.execute(user_id=user_id)


@router.post(
    "/delete/request-otp",
    response_model=dict[str, str],
    status_code=status.HTTP_200_OK,
    summary="Request 6-digit OTP email for passwordless/Google SSO account deletion",
)
async def request_delete_account_otp(
    user_id: UUID = Depends(get_current_learner_id),
    use_case: RequestDeleteAccountOtpUseCase = Depends(get_request_delete_account_otp_use_case),
) -> dict[str, str]:
    try:
        message = await use_case.execute(user_id=user_id)
        return {"message": message}
    except RateLimitError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/delete",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Permanently delete the learner account (PDPL/GDPR, FR-PROFILE-002)",
)
async def delete_account(
    request: DeleteAccountRequestDTO,
    response: Response,
    user_id: UUID = Depends(get_current_learner_id),
    use_case: DeleteAccountUseCase = Depends(get_delete_account_use_case),
) -> Response:
    try:
        await use_case.execute(
            user_id=user_id,
            current_password=request.current_password,
            otp_code=request.otp_code,
        )
    except AccountDeletionError as exc:
        if isinstance(exc, AccountDeletionNotFoundError):
            code = status.HTTP_404_NOT_FOUND
        elif isinstance(exc, AccountDeletionInvalidPasswordError):
            code = status.HTTP_400_BAD_REQUEST
        elif isinstance(exc, AccountDeletionForbiddenError):
            code = status.HTTP_403_FORBIDDEN
        elif isinstance(exc, AccountDeletionBlockedError):
            code = status.HTTP_409_CONFLICT
        else:
            code = status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=code, detail=exc.message) from exc
    response.status_code = status.HTTP_204_NO_CONTENT
    _clear_auth_cookies(response)
    return response


@router.get("/learner-memory", response_model=list[LearnerMemoryResponseDTO])
async def list_learner_memory(
    user_id: UUID = Depends(get_current_learner_id),
    use_case: ListLearnerMemoryUseCase = Depends(get_list_learner_memory_use_case),
) -> list[LearnerMemoryResponseDTO]:
    return await use_case.execute(user_id)


@router.patch("/learner-memory/{memory_id}", response_model=LearnerMemoryResponseDTO)
async def update_learner_memory(
    memory_id: UUID,
    request: UpdateLearnerMemoryRequestDTO,
    user_id: UUID = Depends(get_current_learner_id),
    use_case: UpdateLearnerMemoryUseCase = Depends(get_update_learner_memory_use_case),
) -> LearnerMemoryResponseDTO:
    try:
        return await use_case.execute(user_id, memory_id, request)
    except LearnerMemoryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy mục ghi nhớ."
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.post("/learner-memory/reset", status_code=status.HTTP_204_NO_CONTENT)
async def reset_learner_memory(
    request: ResetLearnerMemoryRequestDTO,
    user_id: UUID = Depends(get_current_learner_id),
    use_case: ResetLearnerMemoryUseCase = Depends(get_reset_learner_memory_use_case),
) -> None:
    try:
        await use_case.execute(user_id, confirmed=request.confirm)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc


@router.get(
    "/concept-masteries",
    response_model=ConceptMasteryListResponseDTO,
    status_code=status.HTTP_200_OK,
    summary="List learner concept masteries with calibration gap and illusion-of-competence flags",
)
async def list_concept_masteries(
    roadmap_id: UUID | None = Query(default=None),
    user_id: UUID = Depends(get_current_learner_id),
    use_case: ListConceptMasteriesUseCase = Depends(get_list_concept_masteries_use_case),
) -> ConceptMasteryListResponseDTO:
    return await use_case.execute(user_id=user_id, roadmap_id=roadmap_id)


@router.get(
    "/notifications",
    response_model=NotificationListResponseDTO,
    status_code=status.HTTP_200_OK,
    summary="List persistent notifications for the authenticated learner",
)
async def list_notifications(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    unread_only: bool = Query(default=False),
    user_id: UUID = Depends(get_current_learner_id),
    use_case: ListNotificationsUseCase = Depends(get_list_notifications_use_case),
) -> NotificationListResponseDTO:
    return await use_case.execute(
        user_id=user_id,
        limit=limit,
        offset=offset,
        unread_only=unread_only,
    )


@router.post(
    "/notifications/read-all",
    response_model=MarkAllNotificationsReadResponseDTO,
    status_code=status.HTTP_200_OK,
    summary="Mark all unread notifications as read",
)
async def mark_all_notifications_read(
    user_id: UUID = Depends(get_current_learner_id),
    use_case: MarkAllNotificationsReadUseCase = Depends(get_mark_all_notifications_read_use_case),
) -> MarkAllNotificationsReadResponseDTO:
    return await use_case.execute(user_id=user_id)


@router.post(
    "/notifications/{notification_id}/read",
    response_model=NotificationItemDTO,
    status_code=status.HTTP_200_OK,
    summary="Mark a single notification as read",
)
async def mark_notification_read(
    notification_id: UUID,
    user_id: UUID = Depends(get_current_learner_id),
    use_case: MarkNotificationReadUseCase = Depends(get_mark_notification_read_use_case),
) -> NotificationItemDTO:
    try:
        return await use_case.execute(notification_id=notification_id, user_id=user_id)
    except NotificationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=exc.message,
        ) from exc


@availabilities_router.get(
    "/me",
    response_model=AvailabilityResponseDTO,
    status_code=status.HTTP_200_OK,
    summary="Get current learner's availability profile",
)
async def get_my_availability(
    user_id: UUID = Depends(get_current_learner_id),
    use_case: GetAvailabilityUseCase = Depends(get_get_availability_use_case),
) -> AvailabilityResponseDTO | JSONResponse:
    try:
        return await use_case.execute(user_id=user_id)
    except AvailabilityDomainException as exc:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            },
        )


@availabilities_router.put(
    "/me",
    response_model=AvailabilityResponseDTO,
    status_code=status.HTTP_200_OK,
    summary="Update current learner's availability profile",
)
async def update_my_availability(
    request: UpdateAvailabilityRequestDTO,
    user_id: UUID = Depends(get_current_learner_id),
    use_case: UpdateAvailabilityUseCase = Depends(get_update_availability_use_case),
) -> AvailabilityResponseDTO | JSONResponse:
    try:
        return await use_case.execute(user_id=user_id, request=request)
    except AvailabilityDomainException as exc:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            },
        )
