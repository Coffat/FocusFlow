"""Admin user, tier and AI-quota management API (UC-26, FR-ADM-001)."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.account.application.dtos.admin_users import (
    AdminChangeTierRequestDTO,
    AdminLockUserRequestDTO,
    AdminRevealPiiRequestDTO,
    AdminRevealPiiResponseDTO,
    AdminUpdateQuotaRequestDTO,
    AdminUserDTO,
    AdminUserListDTO,
)
from src.account.application.use_cases.admin_users import (
    AdminChangeUserTierUseCase,
    AdminGetUserDetailUseCase,
    AdminListUsersUseCase,
    AdminRevealUserPiiUseCase,
    AdminSetUserLockUseCase,
    AdminUpdateUserQuotaUseCase,
)
from src.account.domain.exceptions.admin_users import (
    AdminUserError,
    AdminUserForbiddenError,
    AdminUserInvalidOperationError,
    AdminUserNotFoundError,
)
from src.account.infrastructure.orm.user_orm import UserORM
from src.account.presentation.deps import (
    get_admin_change_user_tier_use_case,
    get_admin_get_user_detail_use_case,
    get_admin_list_users_use_case,
    get_admin_reveal_user_pii_use_case,
    get_admin_set_user_lock_use_case,
    get_admin_update_user_quota_use_case,
    get_current_admin_user,
)

router = APIRouter(prefix="/api/v1/admin/users", tags=["Admin User Management (UC-26)"])


def _http_error(exc: AdminUserError) -> HTTPException:
    if isinstance(exc, AdminUserNotFoundError):
        code = status.HTTP_404_NOT_FOUND
    elif isinstance(exc, AdminUserForbiddenError):
        code = status.HTTP_403_FORBIDDEN
    elif isinstance(exc, AdminUserInvalidOperationError):
        code = status.HTTP_409_CONFLICT
    else:
        code = status.HTTP_400_BAD_REQUEST
    return HTTPException(status_code=code, detail=exc.message)


@router.get("", response_model=AdminUserListDTO, summary="List users (UC-26)")
async def list_users(
    search: str | None = Query(default=None, max_length=100),
    tier: str | None = Query(default=None, pattern="^(FREE|PREMIUM)$"),
    is_locked: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    admin_user: UserORM = Depends(get_current_admin_user),
    use_case: AdminListUsersUseCase = Depends(get_admin_list_users_use_case),
) -> AdminUserListDTO:
    try:
        return await use_case.execute(
            acting_user_id=admin_user.id,
            acting_user_role=admin_user.role,
            search=search,
            tier=tier,
            is_locked=is_locked,
            limit=limit,
            offset=offset,
        )
    except AdminUserError as exc:
        raise _http_error(exc) from exc


@router.post(
    "/{user_id}/reveal-pii",
    response_model=AdminRevealPiiResponseDTO,
    summary="Reveal a user's unmasked email & full_name with mandatory audit reason (PDPL)",
)
async def reveal_user_pii(
    user_id: UUID,
    body: AdminRevealPiiRequestDTO,
    admin_user: UserORM = Depends(get_current_admin_user),
    use_case: AdminRevealUserPiiUseCase = Depends(get_admin_reveal_user_pii_use_case),
) -> AdminRevealPiiResponseDTO:
    try:
        return await use_case.execute(
            acting_user_id=admin_user.id,
            acting_user_role=admin_user.role,
            target_user_id=user_id,
            request=body,
        )
    except AdminUserError as exc:
        raise _http_error(exc) from exc


@router.get("/{user_id}", response_model=AdminUserDTO, summary="Get a single user's detail (UC-26)")
async def get_user_detail(
    user_id: UUID,
    admin_user: UserORM = Depends(get_current_admin_user),
    use_case: AdminGetUserDetailUseCase = Depends(get_admin_get_user_detail_use_case),
) -> AdminUserDTO:
    try:
        return await use_case.execute(
            acting_user_role=admin_user.role,
            target_user_id=user_id,
        )
    except AdminUserError as exc:
        raise _http_error(exc) from exc


@router.patch("/{user_id}/lock", response_model=AdminUserDTO, summary="Lock/unlock a user")
async def set_user_lock(
    user_id: UUID,
    body: AdminLockUserRequestDTO,
    admin_user: UserORM = Depends(get_current_admin_user),
    use_case: AdminSetUserLockUseCase = Depends(get_admin_set_user_lock_use_case),
) -> AdminUserDTO:
    try:
        return await use_case.execute(
            acting_user_id=admin_user.id,
            acting_user_role=admin_user.role,
            target_user_id=user_id,
            request=body,
        )
    except AdminUserError as exc:
        raise _http_error(exc) from exc


@router.patch("/{user_id}/tier", response_model=AdminUserDTO, summary="Change a user's tier")
async def change_user_tier(
    user_id: UUID,
    body: AdminChangeTierRequestDTO,
    admin_user: UserORM = Depends(get_current_admin_user),
    use_case: AdminChangeUserTierUseCase = Depends(get_admin_change_user_tier_use_case),
) -> AdminUserDTO:
    try:
        return await use_case.execute(
            acting_user_id=admin_user.id,
            acting_user_role=admin_user.role,
            target_user_id=user_id,
            request=body,
        )
    except AdminUserError as exc:
        raise _http_error(exc) from exc


@router.patch("/{user_id}/quota", response_model=AdminUserDTO, summary="Adjust a user's AI quota")
async def update_user_quota(
    user_id: UUID,
    body: AdminUpdateQuotaRequestDTO,
    admin_user: UserORM = Depends(get_current_admin_user),
    use_case: AdminUpdateUserQuotaUseCase = Depends(get_admin_update_user_quota_use_case),
) -> AdminUserDTO:
    try:
        return await use_case.execute(
            acting_user_id=admin_user.id,
            acting_user_role=admin_user.role,
            target_user_id=user_id,
            request=body,
        )
    except AdminUserError as exc:
        raise _http_error(exc) from exc
