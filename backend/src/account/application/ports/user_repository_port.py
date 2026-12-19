from datetime import datetime
from typing import Any, Protocol
from uuid import UUID


class UserRepositoryPort(Protocol):
    """Protocol for User and AI Quota persistence operations in Account context."""

    async def find_by_email(self, email: str) -> Any | None:
        """Query user record by email address."""
        ...

    async def find_by_id(self, user_id: UUID) -> Any | None:
        """Query user record by unique identifier."""
        ...

    async def find_by_id_for_update(self, user_id: UUID) -> Any | None:
        """Lock and query user record with SELECT ... FOR UPDATE."""
        ...

    async def create_user_with_quota(
        self,
        user: Any,
        quota: Any = None,
    ) -> Any:
        """Atomically persist a new user entity and default AI quota allocation."""
        ...

    async def update_password(self, user_id: UUID, password_hash: str) -> None:
        """Update password hash for an existing user."""
        ...

    async def update_profile(self, user_id: UUID, full_name: str, timezone: str) -> Any | None:
        """Update full_name and timezone for an existing user."""
        ...

    async def get_quota_by_user_id(self, user_id: UUID) -> Any | None:
        """Query AI quota record by user id."""
        ...

    async def create_or_init_quota(self, user_id: UUID, tier: str = "FREE") -> Any:
        """Create and initialize default AI quota record for user."""
        ...

    async def upgrade_user_to_premium(
        self,
        user_id: UUID,
        *,
        premium_monthly_limit: int = 300,
        premium_expires_at: datetime | None = None,
    ) -> None:
        """Upgrade user's tier to PREMIUM, update expiry, and raise AI quota monthly_limit."""
        ...

    async def find_expired_premium_users_for_update(
        self,
        *,
        now: datetime,
        limit: int = 100,
    ) -> list[Any]:
        """Lock a batch of PREMIUM users whose premium_expires_at < now using SKIP LOCKED."""
        ...

    async def downgrade_user_to_free(
        self,
        user_id: UUID,
        *,
        free_monthly_limit: int = 30,
    ) -> None:
        """Downgrade user's tier to FREE and adjust AI quota monthly_limit safely."""
        ...

    async def reset_monthly_quotas_batch(
        self,
        *,
        now: datetime,
        reset_before: datetime,
        next_cycle_end: datetime,
        limit: int = 200,
    ) -> int:
        """Reset monthly AI quota used_calls=0 in batches using SKIP LOCKED (UC-ACC-09)."""
        ...

    async def list_users_for_admin(
        self,
        *,
        search: str | None,
        tier: str | None,
        is_locked: bool | None,
        limit: int,
        offset: int,
    ) -> tuple[list[tuple[Any, Any | None]], int]:
        """Page users (with their AI quota) for the Admin portal (UC-26)."""
        ...

    async def set_user_locked(self, user_id: UUID, is_locked: bool) -> None:
        """Lock or unlock a user account."""
        ...

    async def set_user_quota(self, user_id: UUID, *, monthly_limit: int, used_calls: int) -> None:
        """Overwrite monthly_limit and used_calls of a user's AI quota."""
        ...

    async def anonymize_and_purge_user(
        self,
        user_id: UUID,
        *,
        anonymized_email: str,
        password_hash: str,
        deleted_at: datetime | None = None,
    ) -> None:
        """Anonymize PII, lock the account and delete personal learner data (GDPR/PDPL)."""
        ...

    async def update_privacy_settings(
        self,
        user_id: UUID,
        *,
        learner_memory_enabled: bool | None = None,
        analytics_consent_enabled: bool | None = None,
        processing_restricted: bool | None = None,
        age_verified_16_plus: bool | None = None,
        privacy_policy_version: str | None = None,
    ) -> Any | None:
        """Update PDPL privacy flags on the user row."""
        ...

    async def get_encrypted_oauth_tokens(self, user_id: UUID) -> list[str]:
        """Return encrypted Google OAuth refresh tokens for a user before deletion."""
        ...
