from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from uuid6 import uuid7

from src.shared_kernel.infrastructure.audit.models import AuditLogORM
from src.shared_kernel.logging import SENSITIVE_KEYS


def _sanitize_value(value: Any, *, depth: int = 0) -> Any:
    if depth >= 8:
        return "[REDACTED_DEPTH_LIMIT]"
    if isinstance(value, Mapping):
        cleaned: dict[str, Any] = {}
        for key, item in value.items():
            key_str = str(key)
            if key_str.lower() in SENSITIVE_KEYS or key_str.lower() in {
                "full_name",
                "raw_ip",
                "ip_address",
                "user_agent",
                "current_password",
                "new_password",
            }:
                cleaned[key_str] = "[REDACTED]"
            else:
                cleaned[key_str] = _sanitize_value(item, depth=depth + 1)
        return cleaned
    if isinstance(value, list):
        return [_sanitize_value(item, depth=depth + 1) for item in value]
    if isinstance(value, tuple):
        return [_sanitize_value(item, depth=depth + 1) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def sanitize_audit_metadata(metadata: dict[str, Any] | None) -> dict[str, Any] | None:
    """Strip secrets, tokens, and raw PII before persisting audit metadata JSONB."""
    if not metadata:
        return None
    sanitized = _sanitize_value(metadata)
    return sanitized if isinstance(sanitized, dict) else None


class SqlAlchemyAuditLogRepository:
    """Append-only repository for `audit_logs`. Never commits; caller manages AsyncUnitOfWork."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def append(
        self,
        *,
        action: str,
        resource_type: str,
        actor_user_id: UUID | None = None,
        target_user_id: UUID | None = None,
        resource_id: str | None = None,
        reason: str | None = None,
        metadata_json: dict[str, Any] | None = None,
        created_at: datetime | None = None,
    ) -> AuditLogORM:
        row = AuditLogORM(
            id=uuid7(),
            actor_user_id=actor_user_id,
            target_user_id=target_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            reason=reason,
            metadata_json=sanitize_audit_metadata(metadata_json),
            created_at=created_at or datetime.now(UTC),
        )
        self._session.add(row)
        await self._session.flush()
        return row
