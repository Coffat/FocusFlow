from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

CURRENT_PRIVACY_POLICY_VERSION = "2026-12-v1"


@dataclass
class User:
    """Domain model representing a registered user / learner in the Account context."""

    id: UUID
    email: str
    password_hash: str
    full_name: str
    timezone: str = "Asia/Ho_Chi_Minh"
    role: str = "LEARNER"
    tier: str = "FREE"
    is_locked: bool = False
    learner_memory_enabled: bool = True
    analytics_consent_enabled: bool = False
    processing_restricted: bool = False
    age_verified_16_plus: bool = False
    privacy_policy_version: str | None = None
    deleted_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def is_account_locked(self) -> bool:
        """Domain rule: checks whether account has been suspended or locked."""
        return self.role == "LOCKED" or self.is_locked

    def is_admin(self) -> bool:
        return self.role == "ADMIN"

    def requires_consent(self) -> bool:
        """PDPL: True if user has not accepted the current privacy policy or confirmed age 16+."""
        return (not self.age_verified_16_plus) or (not self.privacy_policy_version)
