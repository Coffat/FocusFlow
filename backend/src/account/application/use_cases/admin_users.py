"""Admin user, tier and AI-quota management use cases (UC-26)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import structlog

from src.account.application.dtos.admin_users import (
    AdminChangeTierRequestDTO,
    AdminLockUserRequestDTO,
    AdminRevealPiiRequestDTO,
    AdminRevealPiiResponseDTO,
    AdminUpdateQuotaRequestDTO,
    AdminUserDTO,
    AdminUserListDTO,
    AdminUserQuotaDTO,
)
from src.account.application.ports.auth_ports import RefreshTokenRepositoryPort
from src.account.application.ports.user_repository_port import UserRepositoryPort
from src.account.application.use_cases.billing import (
    FREE_MAX_ACTIVE_ROADMAPS,
    FREE_MONTHLY_AI_QUOTA,
    PREMIUM_MONTHLY_AI_QUOTA,
)
from src.account.domain.exceptions.admin_users import (
    AdminUserForbiddenError,
    AdminUserInvalidOperationError,
    AdminUserNotFoundError,
)
from src.account.domain.models.user_consent import (
    mask_email_for_admin,
    mask_full_name_for_admin,
)
from src.account.public_api import UserDowngradedToFreeEvent
from src.planning.public_api import ActiveRoadmapCountQueryPort
from src.shared_kernel.application.audit import AuditLogRepositoryPort, emit_audit_event
from src.shared_kernel.application.event_bus import OutboxRepositoryPort
from src.shared_kernel.application.uow import AsyncUnitOfWork

_logger = structlog.get_logger(__name__)


def _require_admin(role: str) -> None:
    if (role or "").strip().upper() != "ADMIN":
        raise AdminUserForbiddenError("Chỉ quản trị viên mới có quyền quản lý người dùng.")


def _to_dto(
    user: Any,
    quota: Any | None,
    active_roadmaps: int = 0,
    *,
    mask_pii: bool = False,
) -> AdminUserDTO:
    return AdminUserDTO(
        id=user.id,
        email=mask_email_for_admin(user.email) if mask_pii else user.email,
        full_name=mask_full_name_for_admin(user.full_name) if mask_pii else user.full_name,
        role=user.role,
        tier=user.tier,
        premium_expires_at=user.premium_expires_at,
        is_locked=bool(user.is_locked),
        created_at=user.created_at,
        active_roadmaps=active_roadmaps,
        quota=(
            AdminUserQuotaDTO(
                monthly_limit=quota.monthly_limit,
                used_calls=quota.used_calls,
                reserved_calls=quota.reserved_calls,
            )
            if quota is not None
            else None
        ),
    )


class AdminListUsersUseCase:
    def __init__(
        self,
        *,
        user_repo: UserRepositoryPort,
        roadmap_counts: ActiveRoadmapCountQueryPort | None = None,
        audit_log_repo: AuditLogRepositoryPort | None = None,
        uow: AsyncUnitOfWork | None = None,
    ) -> None:
        self._user_repo = user_repo
        self._roadmap_counts = roadmap_counts
        self._audit_log_repo = audit_log_repo
        self._uow = uow

    async def execute(
        self,
        *,
        acting_user_role: str,
        acting_user_id: UUID | None = None,
        search: str | None = None,
        tier: str | None = None,
        is_locked: bool | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> AdminUserListDTO:
        _require_admin(acting_user_role)
        rows, total = await self._user_repo.list_users_for_admin(
            search=search, tier=tier, is_locked=is_locked, limit=limit, offset=offset
        )
        counts: dict[UUID, int] = {}
        if self._roadmap_counts is not None:
            counts = await self._roadmap_counts.count_active_roadmaps_by_user(
                [u.id for u, _ in rows]
            )
        if self._audit_log_repo is not None:
            metadata = {
                "has_search": bool(search and search.strip()),
                "tier": tier,
                "is_locked": is_locked,
                "limit": limit,
                "offset": offset,
                "returned_count": len(rows),
                "total": total,
            }
            if self._uow is not None:
                async with self._uow:
                    await self._audit_log_repo.append(
                        action="ADMIN_LIST_USERS",
                        resource_type="user",
                        actor_user_id=acting_user_id,
                        metadata_json=metadata,
                    )
                    await self._uow.commit()
            else:
                await self._audit_log_repo.append(
                    action="ADMIN_LIST_USERS",
                    resource_type="user",
                    actor_user_id=acting_user_id,
                    metadata_json=metadata,
                )
        emit_audit_event(
            "ADMIN_LIST_USERS",
            actor_id=str(acting_user_id) if acting_user_id else None,
            after={"returned_count": len(rows), "total": total},
        )
        return AdminUserListDTO(
            items=[_to_dto(u, q, counts.get(u.id, 0), mask_pii=True) for u, q in rows],
            total=total,
        )


class AdminGetUserDetailUseCase:
    def __init__(
        self,
        *,
        user_repo: UserRepositoryPort,
        roadmap_counts: ActiveRoadmapCountQueryPort | None = None,
    ) -> None:
        self._user_repo = user_repo
        self._roadmap_counts = roadmap_counts

    async def execute(
        self,
        *,
        acting_user_role: str,
        target_user_id: UUID,
    ) -> AdminUserDTO:
        _require_admin(acting_user_role)
        user = await self._user_repo.find_by_id(target_user_id)
        if user is None:
            raise AdminUserNotFoundError("Không tìm thấy người dùng.")
        quota = await self._user_repo.get_quota_by_user_id(user.id)
        active_roadmaps = 0
        if self._roadmap_counts is not None:
            counts = await self._roadmap_counts.count_active_roadmaps_by_user([user.id])
            active_roadmaps = counts.get(user.id, 0)
        return _to_dto(user, quota, active_roadmaps, mask_pii=True)


class AdminRevealUserPiiUseCase:
    """Break-glass reveal of a user's unmasked email & full_name with mandatory audit log (PDPL)."""

    def __init__(
        self,
        *,
        user_repo: UserRepositoryPort,
        audit_log_repo: AuditLogRepositoryPort,
        uow: AsyncUnitOfWork,
    ) -> None:
        self._user_repo = user_repo
        self._audit_log_repo = audit_log_repo
        self._uow = uow

    async def execute(
        self,
        *,
        acting_user_id: UUID,
        acting_user_role: str,
        target_user_id: UUID,
        request: AdminRevealPiiRequestDTO,
        now: datetime | None = None,
    ) -> AdminRevealPiiResponseDTO:
        _require_admin(acting_user_role)
        clean_reason = request.reason.strip()
        if len(clean_reason) < 5:
            raise AdminUserInvalidOperationError(
                "Lý do xem thông tin cá nhân (PII) phải có tối thiểu 5 ký tự."
            )
        effective_now = now or datetime.now(UTC)
        async with self._uow:
            user = await self._user_repo.find_by_id(target_user_id)
            if user is None:
                raise AdminUserNotFoundError("Không tìm thấy người dùng.")
            await self._audit_log_repo.append(
                action="ADMIN_REVEAL_USER_PII",
                resource_type="user_pii",
                actor_user_id=acting_user_id,
                target_user_id=user.id,
                resource_id=str(user.id),
                reason=clean_reason,
                created_at=effective_now,
            )
            await self._uow.commit()
        emit_audit_event(
            "ADMIN_REVEAL_USER_PII",
            actor_id=str(acting_user_id),
            target_id=str(user.id),
            reason=clean_reason,
        )
        return AdminRevealPiiResponseDTO(
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            reason=clean_reason,
            revealed_at=effective_now,
        )


class _AdminUserMutation:
    def __init__(
        self,
        *,
        user_repo: UserRepositoryPort,
        uow: AsyncUnitOfWork,
        roadmap_counts: ActiveRoadmapCountQueryPort | None = None,
    ) -> None:
        self._user_repo = user_repo
        self._uow = uow
        self._roadmap_counts = roadmap_counts

    async def _get_active_roadmaps(self, user_id: UUID) -> int:
        if self._roadmap_counts is None:
            return 0
        counts = await self._roadmap_counts.count_active_roadmaps_by_user([user_id])
        return counts.get(user_id, 0)

    async def _load_target(self, acting: UUID, role: str, target: UUID) -> Any:
        _require_admin(role)
        user = await self._user_repo.find_by_id_for_update(target)
        if user is None:
            raise AdminUserNotFoundError("Không tìm thấy người dùng.")
        if user.id == acting:
            raise AdminUserForbiddenError(
                "Quản trị viên không được tự thay đổi tài khoản của mình."
            )
        if (user.role or "").upper() == "ADMIN":
            raise AdminUserForbiddenError("Không được thay đổi tài khoản quản trị viên khác.")
        return user


class AdminSetUserLockUseCase(_AdminUserMutation):
    def __init__(
        self,
        *,
        user_repo: UserRepositoryPort,
        refresh_token_repo: RefreshTokenRepositoryPort,
        uow: AsyncUnitOfWork,
        roadmap_counts: ActiveRoadmapCountQueryPort | None = None,
    ) -> None:
        super().__init__(user_repo=user_repo, uow=uow, roadmap_counts=roadmap_counts)
        self._refresh_token_repo = refresh_token_repo

    async def execute(
        self,
        *,
        acting_user_id: UUID,
        acting_user_role: str,
        target_user_id: UUID,
        request: AdminLockUserRequestDTO,
    ) -> AdminUserDTO:
        async with self._uow:
            user = await self._load_target(acting_user_id, acting_user_role, target_user_id)
            was_locked = bool(user.is_locked)
            await self._user_repo.set_user_locked(user.id, request.is_locked)
            quota = await self._user_repo.get_quota_by_user_id(user.id)
            await self._uow.commit()
        if request.is_locked:
            try:
                await self._refresh_token_repo.revoke_all_for_user(str(user.id))
            except Exception:  # Redis unreachable must not undo the lock.
                _logger.warning("admin_lock_revoke_failed", target_user_id=str(user.id))
        emit_audit_event(
            "admin.user.lock_changed",
            actor_id=str(acting_user_id),
            target_id=str(user.id),
            before={"is_locked": was_locked},
            after={"is_locked": request.is_locked},
            reason=request.reason,
        )
        user.is_locked = request.is_locked
        active_roadmaps = await self._get_active_roadmaps(user.id)
        return _to_dto(user, quota, active_roadmaps)


class AdminChangeUserTierUseCase(_AdminUserMutation):
    def __init__(
        self,
        *,
        user_repo: UserRepositoryPort,
        outbox_repo: OutboxRepositoryPort,
        uow: AsyncUnitOfWork,
        roadmap_counts: ActiveRoadmapCountQueryPort | None = None,
    ) -> None:
        super().__init__(user_repo=user_repo, uow=uow, roadmap_counts=roadmap_counts)
        self._outbox_repo = outbox_repo

    async def execute(
        self,
        *,
        acting_user_id: UUID,
        acting_user_role: str,
        target_user_id: UUID,
        request: AdminChangeTierRequestDTO,
        now: datetime | None = None,
    ) -> AdminUserDTO:
        effective_now = now or datetime.now(UTC)
        async with self._uow:
            user = await self._load_target(acting_user_id, acting_user_role, target_user_id)
            previous_tier = user.tier
            if request.tier == "PREMIUM":
                await self._user_repo.upgrade_user_to_premium(
                    user.id,
                    premium_monthly_limit=PREMIUM_MONTHLY_AI_QUOTA,
                    premium_expires_at=effective_now + timedelta(days=request.duration_days),
                )
            else:
                await self._user_repo.downgrade_user_to_free(
                    user.id, free_monthly_limit=FREE_MONTHLY_AI_QUOTA
                )
                await self._outbox_repo.add_events(
                    [
                        UserDowngradedToFreeEvent(
                            aggregate_type="User",
                            aggregate_id=user.id,
                            user_id=user.id,
                            expired_at=effective_now,
                            max_active_roadmaps=FREE_MAX_ACTIVE_ROADMAPS,
                        )
                    ]
                )
            refreshed = await self._user_repo.find_by_id(user.id)
            quota = await self._user_repo.get_quota_by_user_id(user.id)
            await self._uow.commit()
        emit_audit_event(
            "admin.user.tier_changed",
            actor_id=str(acting_user_id),
            target_id=str(user.id),
            before={"tier": previous_tier},
            after={"tier": request.tier},
            reason=request.reason,
        )
        active_roadmaps = await self._get_active_roadmaps(user.id)
        return _to_dto(refreshed or user, quota, active_roadmaps)


class AdminUpdateUserQuotaUseCase(_AdminUserMutation):
    async def execute(
        self,
        *,
        acting_user_id: UUID,
        acting_user_role: str,
        target_user_id: UUID,
        request: AdminUpdateQuotaRequestDTO,
    ) -> AdminUserDTO:
        if request.monthly_limit is None and not request.reset_used_calls:
            raise AdminUserInvalidOperationError(
                "Cần chỉ định hạn mức AI mới hoặc đặt lại số lượt đã sử dụng."
            )
        async with self._uow:
            user = await self._load_target(acting_user_id, acting_user_role, target_user_id)
            quota = await self._user_repo.get_quota_by_user_id(user.id)
            if quota is None:
                raise AdminUserNotFoundError("Người dùng chưa có hạn ngạch AI.")
            previous_limit = int(quota.monthly_limit)
            previous_used = int(quota.used_calls)
            used = 0 if request.reset_used_calls else previous_used
            reserved = int(quota.reserved_calls)
            new_limit = request.monthly_limit or int(quota.monthly_limit)
            if new_limit < used + reserved:
                raise AdminUserInvalidOperationError(
                    "Hạn mức hàng tháng phải lớn hơn hoặc bằng tổng số lượt đã dùng và đang giữ chỗ hiện tại."
                )
            await self._user_repo.set_user_quota(user.id, monthly_limit=new_limit, used_calls=used)
            quota = await self._user_repo.get_quota_by_user_id(user.id)
            await self._uow.commit()
        emit_audit_event(
            "admin.user.quota_changed",
            actor_id=str(acting_user_id),
            target_id=str(user.id),
            before={"monthly_limit": previous_limit, "used_calls": previous_used},
            after={"monthly_limit": new_limit, "used_calls": used},
            reason=request.reason,
        )
        active_roadmaps = await self._get_active_roadmaps(user.id)
        return _to_dto(user, quota, active_roadmaps)
