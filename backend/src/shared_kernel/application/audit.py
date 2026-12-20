"""Centralized structured audit stream (BUSR-11, FR-ADM-001/002, PDPL).

Audit events are emitted as structured log records on the dedicated
``focusflow.audit`` logger with ``stream="audit"`` so log shippers can route them
separately from application logs. Persistent audit records for PDPL accountability
are written via ``AuditLogRepositoryPort`` into ``audit_logs``.
Values passed here must already be free of secrets/tokens/raw PII.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

import structlog

_audit_logger = structlog.get_logger("focusflow.audit")


class AuditLogRepositoryPort(Protocol):
    """Port for persisting append-only audit events into `audit_logs`."""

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
    ) -> Any: ...


def emit_audit_event(
    action: str,
    *,
    actor_id: str | None,
    outcome: str = "SUCCESS",
    target_id: str | None = None,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    reason: str | None = None,
    **context: Any,
) -> None:
    """Emit one audit record: who (actor) did what (action) to whom (target), before/after."""
    log = _audit_logger.warning if outcome == "DENIED" else _audit_logger.info
    log(
        "audit_event",
        stream="audit",
        action=action,
        outcome=outcome,
        actor_id=actor_id,
        target_id=target_id,
        before=before,
        after=after,
        reason=reason,
        **context,
    )
