from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    select,
    text,
    update,
)
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from src.shared_kernel.application.ai_provider_config import StoredAIProviderConfig
from src.shared_kernel.domain.ai_provider_config import AIProviderConfig
from src.shared_kernel.infrastructure.database.session import Base
from src.shared_kernel.infrastructure.security.encryption import decrypt_token, encrypt_token


class AIProviderConfigORM(Base):
    __tablename__ = "ai_provider_configs"
    __table_args__ = (
        CheckConstraint(
            "provider IN ('gemini','openai','anthropic')", name="chk_ai_config_provider"
        ),
        CheckConstraint(
            "thinking_control IN ('model_suffix','param')", name="chk_ai_config_thinking"
        ),
        CheckConstraint("version > 0", name="chk_ai_config_version"),
        CheckConstraint(
            "(input_price_per_million IS NULL AND cached_input_price_per_million IS NULL "
            "AND output_price_per_million IS NULL) OR "
            "(input_price_per_million IS NOT NULL AND input_price_per_million BETWEEN 0 AND 1000000 "
            "AND cached_input_price_per_million IS NOT NULL AND cached_input_price_per_million BETWEEN 0 AND 1000000 "
            "AND output_price_per_million IS NOT NULL AND output_price_per_million BETWEEN 0 AND 1000000)",
            name="chk_ai_config_prices",
        ),
        Index(
            "uq_ai_provider_config_active",
            "is_active",
            unique=True,
            postgresql_where=text("is_active"),
        ),
    )
    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    provider: Mapped[str] = mapped_column(String(30))
    model: Mapped[str] = mapped_column(String(200))
    base_url: Mapped[str | None] = mapped_column(String(2048))
    api_key_encrypted: Mapped[str | None] = mapped_column(Text)
    api_key_last4: Mapped[str | None] = mapped_column(String(4))
    model_low: Mapped[str | None] = mapped_column(String(200))
    model_medium: Mapped[str | None] = mapped_column(String(200))
    model_high: Mapped[str | None] = mapped_column(String(200))
    input_price_per_million: Mapped[Decimal | None] = mapped_column(Numeric(18, 8))
    cached_input_price_per_million: Mapped[Decimal | None] = mapped_column(Numeric(18, 8))
    output_price_per_million: Mapped[Decimal | None] = mapped_column(Numeric(18, 8))
    thinking_control: Mapped[str] = mapped_column(String(30))
    is_active: Mapped[bool] = mapped_column(Boolean)
    version: Mapped[int] = mapped_column(Integer)
    updated_by_user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SqlAlchemyAIConfigRepository:
    def __init__(self, session: AsyncSession, encryption_key: str) -> None:
        self.session = session
        self.encryption_key = encryption_key

    def _entry(self, row: AIProviderConfigORM) -> StoredAIProviderConfig:
        return StoredAIProviderConfig(
            id=row.id,
            version=row.version,
            updated_by_user_id=row.updated_by_user_id,
            created_at=row.created_at,
            config=AIProviderConfig(
                provider=row.provider,
                model=row.model,
                base_url=row.base_url,
                api_key=decrypt_token(row.api_key_encrypted, self.encryption_key)
                if row.api_key_encrypted
                else "",
                model_low=row.model_low,
                model_medium=row.model_medium,
                model_high=row.model_high,
                thinking_control=row.thinking_control,
                input_price_per_million=row.input_price_per_million,
                cached_input_price_per_million=row.cached_input_price_per_million,
                output_price_per_million=row.output_price_per_million,
            ),
        )

    async def active(self) -> StoredAIProviderConfig | None:
        row = await self.session.scalar(
            select(AIProviderConfigORM).where(AIProviderConfigORM.is_active.is_(True))
        )
        return self._entry(row) if row else None

    async def get_by_version(self, version: int) -> StoredAIProviderConfig | None:
        row = await self.session.scalar(
            select(AIProviderConfigORM).where(AIProviderConfigORM.version == version)
        )
        return self._entry(row) if row else None

    async def history(self, limit: int) -> list[StoredAIProviderConfig]:
        rows = await self.session.scalars(
            select(AIProviderConfigORM).order_by(AIProviderConfigORM.version.desc()).limit(limit)
        )
        return [self._entry(row) for row in rows]

    async def lock_updates(self) -> None:
        # Also serializes the initial insert when there is no active row to lock.
        await self.session.execute(text("SELECT pg_advisory_xact_lock(641087211)"))

    async def append(self, entry: StoredAIProviderConfig) -> None:
        await self.session.execute(
            update(AIProviderConfigORM)
            .where(AIProviderConfigORM.is_active.is_(True))
            .values(is_active=False)
        )
        config = entry.config
        self.session.add(
            AIProviderConfigORM(
                id=entry.id,
                provider=config.provider,
                model=config.model,
                base_url=config.base_url,
                api_key_encrypted=encrypt_token(config.api_key, self.encryption_key)
                if config.api_key
                else None,
                api_key_last4=config.api_key[-4:] if config.api_key else None,
                model_low=config.model_low,
                model_medium=config.model_medium,
                model_high=config.model_high,
                thinking_control=config.thinking_control,
                input_price_per_million=config.input_price_per_million,
                cached_input_price_per_million=config.cached_input_price_per_million,
                output_price_per_million=config.output_price_per_million,
                is_active=True,
                version=entry.version,
                updated_by_user_id=entry.updated_by_user_id,
                created_at=entry.created_at,
                updated_at=entry.created_at,
            )
        )
        await self.session.flush()
