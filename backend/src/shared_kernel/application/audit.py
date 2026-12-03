"""Centralized structured audit stream (BUSR-11, FR-ADM-001/002).

Audit events are emitted as structured log records on the dedicated
``focusflow.audit`` logger with ``stream="audit"`` so log shippers can route them
separately from application logs. No new table is required (35-table baseline);
values passed here must already be free of secrets/PII (ids, enums, counters).
"""

from __future__ import annotations

from typing import Any

import structlog

_audit_logger = structlog.get_logger("focusflow.audit")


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
