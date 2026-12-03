"""Session lifetime policy (FR-ADM-001, ADR-008). Pure functions, no I/O."""

from __future__ import annotations

ACCESS_TOKEN_SECONDS = 15 * 60


def is_admin_role(role: str) -> bool:
    return (role or "").strip().upper() == "ADMIN"


def refresh_family_ttl_seconds(role: str, *, default_days: int, admin_max_hours: int) -> int:
    """Absolute lifetime of a refresh-token family: 8h for ADMIN, 7d for others."""
    if is_admin_role(role):
        return admin_max_hours * 3600
    return default_days * 86400


def access_token_seconds(
    role: str,
    *,
    base_seconds: int = ACCESS_TOKEN_SECONDS,
    family_remaining_seconds: int | None = None,
) -> int:
    """Access token TTL; for ADMIN never outlives the absolute session deadline."""
    if is_admin_role(role) and family_remaining_seconds is not None:
        return max(1, min(base_seconds, family_remaining_seconds))
    return base_seconds
