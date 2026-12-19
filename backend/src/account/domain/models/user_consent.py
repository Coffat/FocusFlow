from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class ConsentPurpose(StrEnum):
    TERMS_AND_PRIVACY = "TERMS_AND_PRIVACY"
    AGE_CONFIRMATION_16_PLUS = "AGE_CONFIRMATION_16_PLUS"
    ANALYTICS = "ANALYTICS"
    AI_MEMORY_PERSONALIZATION = "AI_MEMORY_PERSONALIZATION"
    PROCESSING_RESTRICTION = "PROCESSING_RESTRICTION"


class ConsentSource(StrEnum):
    REGISTER_FORM = "REGISTER_FORM"
    GOOGLE_SSO = "GOOGLE_SSO"
    PRIVACY_SETTINGS = "PRIVACY_SETTINGS"
    ACCOUNT_DELETED = "ACCOUNT_DELETED"


@dataclass(frozen=True, slots=True)
class UserConsentRecord:
    """Immutable append-only proof of consent grant/withdrawal (PDPL)."""

    id: UUID
    user_id: UUID
    purpose: ConsentPurpose
    granted: bool
    policy_version: str
    source: ConsentSource
    created_at: datetime
    ip_hash: str | None = None
    user_agent: str | None = None


def hash_ip_address(raw_ip: str | None) -> str | None:
    """Return sha256 hex digest of an IP address; never persist raw IP."""
    cleaned = (raw_ip or "").strip()
    if not cleaned:
        return None
    return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()


def truncate_user_agent(user_agent: str | None, max_len: int = 255) -> str | None:
    cleaned = (user_agent or "").strip()
    if not cleaned:
        return None
    return cleaned[:max_len]


def mask_email_for_admin(email: str) -> str:
    """Mask email for default admin list views (e.g., `n***@gmail.com`)."""
    cleaned = (email or "").strip()
    if "@" not in cleaned:
        return "***"
    local, domain = cleaned.split("@", 1)
    if not local or not domain:
        return "***"
    return f"{local[0]}***@{domain}"


def mask_full_name_for_admin(full_name: str) -> str:
    """Mask full name for default admin list views (e.g., `N*** A***`)."""
    cleaned = (full_name or "").strip()
    if not cleaned:
        return "***"
    parts = [p for p in cleaned.split() if p]
    return " ".join(f"{p[0]}***" for p in parts)
