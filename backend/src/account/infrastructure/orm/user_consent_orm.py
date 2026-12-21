from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from uuid6 import uuid7

from src.shared_kernel.infrastructure.database.session import Base


class UserConsentORM(Base):
    """Append-only PDPL consent proof table (`user_consents`)."""

    __tablename__ = "user_consents"
    __table_args__ = (
        CheckConstraint(
            "purpose IN ('TERMS_AND_PRIVACY', 'AGE_CONFIRMATION_16_PLUS', 'ANALYTICS', "
            "'AI_MEMORY_PERSONALIZATION', 'PROCESSING_RESTRICTION')",
            name="chk_user_consents_purpose",
        ),
        CheckConstraint(
            "source IN ('REGISTER_FORM', 'GOOGLE_SSO', 'PRIVACY_SETTINGS', 'ACCOUNT_DELETED')",
            name="chk_user_consents_source",
        ),
        Index("idx_user_consents_user_created", "user_id", "created_at"),
        Index("idx_user_consents_user_purpose", "user_id", "purpose", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid7)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE", name="fk_user_consents_user"),
        nullable=False,
    )
    purpose: Mapped[str] = mapped_column(String(50), nullable=False)
    granted: Mapped[bool] = mapped_column(Boolean, nullable=False)
    policy_version: Mapped[str] = mapped_column(String(32), nullable=False)
    source: Mapped[str] = mapped_column(String(40), nullable=False)
    ip_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
