import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.account.domain.models.user import User
from src.account.infrastructure.orm.user_orm import AIQuotaORM, UserORM


class SqlAlchemyUserRepository:
    """SQLAlchemy 2.0 Async Repository implementation for User and AI Quota persistence.

    Adheres strictly to the architectural rule: Repository only performs add/flush,
    NEVER commits transactions. Transactions are managed by AsyncUnitOfWork.
    """

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def find_by_email(self, email: str) -> UserORM | None:
        """Query user record by email address."""
        stmt = select(UserORM).where(UserORM.email == email.lower().strip())
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_by_id(self, user_id: uuid.UUID) -> UserORM | None:
        """Query user record by unique identifier."""
        stmt = select(UserORM).where(UserORM.id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_by_id_for_update(self, user_id: uuid.UUID) -> UserORM | None:
        """Lock and query user record with SELECT ... FOR UPDATE."""
        stmt = select(UserORM).where(UserORM.id == user_id).with_for_update()
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_user_with_quota(
        self, user: UserORM | User | Any, quota: AIQuotaORM | Any = None
    ) -> UserORM:
        """Persist a new user entity and their default AI quota allocation without committing."""
        if isinstance(user, User):
            user_orm = UserORM(
                id=user.id or uuid.uuid4(),
                email=user.email,
                password_hash=user.password_hash,
                full_name=user.full_name,
                timezone=user.timezone,
                role=user.role,
                tier=user.tier,
                is_locked=user.is_locked,
            )
        else:
            user_orm = user

        self.session.add(user_orm)
        await self.session.flush()

        now = datetime.now(UTC)
        if quota is None:
            quota = AIQuotaORM(
                id=uuid.uuid4(),
                user_id=user_orm.id,
                monthly_limit=30,
                used_calls=0,
                reserved_calls=0,
                tokens_consumed=0,
                cycle_start=now,
                cycle_end=now + timedelta(days=30),
            )
        else:
            quota.user_id = user_orm.id

        self.session.add(quota)
        await self.session.flush()
        await self.session.refresh(user_orm)
        return user_orm

    async def update_password(self, user_id: uuid.UUID, password_hash: str) -> None:
        """Update password hash of an existing user record."""
        user = await self.find_by_id(user_id)
        if user is not None:
            user.password_hash = password_hash
            await self.session.flush()

    async def update_profile(
        self,
        user_id: uuid.UUID,
        full_name: str,
        timezone: str,
        notification_preferences: dict[str, bool] | None = None,
    ) -> UserORM | None:
        """Update full_name, timezone, and optional notification_preferences for an existing user record."""
        user = await self.find_by_id(user_id)
        if user is not None:
            user.full_name = full_name
            user.timezone = timezone
            if notification_preferences is not None:
                merged_prefs = dict(user.notification_preferences or {})
                merged_prefs.update(notification_preferences)
                user.notification_preferences = merged_prefs
            await self.session.flush()
        return user

    async def get_quota_by_user_id(self, user_id: uuid.UUID) -> AIQuotaORM | None:
        """Query AI quota record by user id."""
        stmt = select(AIQuotaORM).where(AIQuotaORM.user_id == user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_or_init_quota(self, user_id: uuid.UUID, tier: str = "FREE") -> AIQuotaORM:
        """Create and initialize default AI quota record for user."""
        monthly_limit = 300 if tier == "PREMIUM" else 30
        now = datetime.now(UTC)
        quota = AIQuotaORM(
            id=uuid.uuid4(),
            user_id=user_id,
            monthly_limit=monthly_limit,
            used_calls=0,
            reserved_calls=0,
            tokens_consumed=0,
            cycle_start=now,
            cycle_end=now + timedelta(days=30),
        )
        self.session.add(quota)
        await self.session.flush()
        return quota

    async def upgrade_user_to_premium(
        self,
        user_id: uuid.UUID,
        *,
        premium_monthly_limit: int = 300,
        premium_expires_at: datetime | None = None,
    ) -> None:
        """Upgrade user's tier to PREMIUM, update expiry, and raise AI quota monthly_limit without committing."""
        user = await self.find_by_id_for_update(user_id)
        if user is not None:
            user.tier = "PREMIUM"
            if premium_expires_at is not None:
                user.premium_expires_at = premium_expires_at
            await self.session.flush()

        stmt = select(AIQuotaORM).where(AIQuotaORM.user_id == user_id).with_for_update()
        quota = (await self.session.execute(stmt)).scalar_one_or_none()
        if quota is None:
            now = datetime.now(UTC)
            quota = AIQuotaORM(
                id=uuid.uuid4(),
                user_id=user_id,
                monthly_limit=premium_monthly_limit,
                used_calls=0,
                reserved_calls=0,
                tokens_consumed=0,
                cycle_start=now,
                cycle_end=now + timedelta(days=30),
            )
            self.session.add(quota)
        else:
            quota.monthly_limit = max(quota.monthly_limit, premium_monthly_limit)
        await self.session.flush()

    async def find_expired_premium_users_for_update(
        self,
        *,
        now: datetime,
        limit: int = 100,
    ) -> list[UserORM]:
        """Lock a batch of expired PREMIUM users using FOR UPDATE SKIP LOCKED (UC-ACC-10)."""
        stmt = (
            select(UserORM)
            .where(
                UserORM.tier == "PREMIUM",
                UserORM.premium_expires_at.is_not(None),
                UserORM.premium_expires_at < now,
            )
            .order_by(UserORM.premium_expires_at.asc())
            .limit(max(1, min(limit, 500)))
            .with_for_update(skip_locked=True)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def downgrade_user_to_free(
        self,
        user_id: uuid.UUID,
        *,
        free_monthly_limit: int = 30,
    ) -> None:
        """Downgrade user's tier to FREE and clamp AI quota safely respecting DB check constraints."""
        user = await self.find_by_id_for_update(user_id)
        if user is not None:
            user.tier = "FREE"
            await self.session.flush()

        stmt = select(AIQuotaORM).where(AIQuotaORM.user_id == user_id).with_for_update()
        quota = (await self.session.execute(stmt)).scalar_one_or_none()
        if quota is not None:
            reserved = int(quota.reserved_calls or 0)
            target_limit = max(free_monthly_limit, reserved)
            quota.used_calls = min(int(quota.used_calls or 0), max(0, target_limit - reserved))
            quota.monthly_limit = target_limit
            await self.session.flush()

    async def reset_monthly_quotas_batch(
        self,
        *,
        now: datetime,
        reset_before: datetime,
        next_cycle_end: datetime,
        limit: int = 200,
    ) -> int:
        """Reset monthly AI quota used_calls=0 in batches using SKIP LOCKED (UC-ACC-09)."""
        stmt = (
            select(AIQuotaORM, UserORM.tier)
            .join(UserORM, UserORM.id == AIQuotaORM.user_id)
            .where(AIQuotaORM.cycle_start < reset_before)
            .order_by(AIQuotaORM.cycle_start.asc())
            .limit(max(1, min(limit, 500)))
            .with_for_update(of=AIQuotaORM, skip_locked=True)
        )
        rows = (await self.session.execute(stmt)).all()
        for quota, tier in rows:
            reserved = int(quota.reserved_calls or 0)
            tier_limit = 300 if tier == "PREMIUM" else 30
            quota.used_calls = 0
            quota.monthly_limit = max(tier_limit, reserved)
            quota.cycle_start = now
            quota.cycle_end = next_cycle_end
        if rows:
            await self.session.flush()
        return len(rows)


# Legacy alias for backward compatibility
SqlUserRepository = SqlAlchemyUserRepository
