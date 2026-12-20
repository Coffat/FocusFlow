from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from src.account.domain.models.user_consent import (
    ConsentPurpose,
    ConsentSource,
    UserConsentRecord,
)


class UserConsentRepositoryPort(Protocol):
    """Append-only repository port for PDPL consent proofs (`user_consents`)."""

    async def append_consent(
        self,
        *,
        user_id: UUID,
        purpose: ConsentPurpose | str,
        granted: bool,
        policy_version: str,
        source: ConsentSource | str,
        ip_hash: str | None = None,
        user_agent: str | None = None,
        created_at: datetime | None = None,
    ) -> UserConsentRecord: ...

    async def list_by_user_id(
        self,
        user_id: UUID,
        *,
        limit: int = 100,
    ) -> list[UserConsentRecord]: ...
