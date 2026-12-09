"""Real PostgreSQL check in a transaction-local schema; no existing configuration is touched."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from uuid6 import uuid7

from src.shared_kernel.application.ai_provider_config import StoredAIProviderConfig
from src.shared_kernel.config import get_settings
from src.shared_kernel.domain.ai_provider_config import AIProviderConfig
from src.shared_kernel.infrastructure.external_ai.provider_config_repository import (
    AIProviderConfigORM,
    SqlAlchemyAIConfigRepository,
)
from src.shared_kernel.infrastructure.security.encryption import generate_fernet_key


@pytest.mark.asyncio
async def test_postgres_encrypted_history_and_single_active_constraint() -> None:
    settings = get_settings()
    assert settings.environment == "test"
    engine = create_async_engine(settings.database_url)
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            try:
                schema = "aiconfig_test_" + uuid7().hex
                await connection.execute(text(f'CREATE SCHEMA "{schema}"'))
                await connection.execute(text(f'SET LOCAL search_path TO "{schema}"'))
                await connection.run_sync(AIProviderConfigORM.__table__.create)
                async with AsyncSession(
                    bind=connection,
                    expire_on_commit=False,
                    join_transaction_mode="create_savepoint",
                ) as session:
                    repository = SqlAlchemyAIConfigRepository(session, generate_fernet_key())
                    assert await repository.active() is None
                    config = AIProviderConfig(
                        provider="gemini",
                        model="gemini-4-hydrogen-medium",
                        api_key="FIXTURE_SECRET_NOT_A_LIVE_KEY",
                        base_url="https://gateway.example.invalid",
                        input_price_per_million=Decimal("2"),
                        cached_input_price_per_million=Decimal("0.1"),
                        output_price_per_million=Decimal("3"),
                    )
                    first = StoredAIProviderConfig(uuid7(), config, 1, uuid7(), datetime.now(UTC))
                    await repository.append(first)
                    ciphertext = await session.scalar(select(AIProviderConfigORM.api_key_encrypted))
                    assert ciphertext and config.api_key not in ciphertext
                    restored = await repository.active()
                    assert restored and restored.config.api_key == config.api_key
                    assert restored.config.input_price_per_million == Decimal("2")
                    assert restored.config.cached_input_price_per_million == Decimal("0.1")
                    second = StoredAIProviderConfig(
                        uuid7(), config, 2, first.updated_by_user_id, datetime.now(UTC)
                    )
                    await repository.append(second)
                    assert [item.version for item in await repository.history(10)] == [2, 1]
                    active = await repository.active()
                    assert active and active.version == 2
                    async with session.begin_nested() as price_check:
                        with pytest.raises(IntegrityError):
                            await session.execute(
                                text(
                                    "UPDATE ai_provider_configs SET output_price_per_million = NULL WHERE version = 2"
                                )
                            )
                        await price_check.rollback()
                    async with session.begin_nested() as nested:
                        # A raw conflicting active row must fail even if an application bypasses the repository.
                        with pytest.raises(IntegrityError):
                            await session.execute(
                                text(
                                    "UPDATE ai_provider_configs SET is_active = true WHERE version = 1"
                                )
                            )
                        await nested.rollback()
                    # The admin dashboard must not advertise unknown costs as complete totals.
                    from src.account.infrastructure.orm.user_orm import AIUsageLogORM
                    from src.account.infrastructure.repositories.admin_dashboard_repository import (
                        SqlAlchemyAdminDashboardRepository,
                    )

                    await session.execute(text("CREATE TABLE users (id UUID PRIMARY KEY)"))
                    await session.run_sync(
                        lambda sync: AIUsageLogORM.__table__.create(sync.connection())
                    )
                    user_id = uuid7()
                    await session.execute(
                        text("INSERT INTO users (id) VALUES (:id)"), {"id": user_id}
                    )
                    for cost, metadata in [
                        ("1.5", {}),
                        ("123", {"cost_status": "UNPRICED"}),
                        ("456", {"usage_completeness": "UNKNOWN"}),
                        ("0", {"usage_source": "CACHE", "pricing_version": "UNPRICED"}),
                        ("0.2", {"usage_completeness": "PARTIAL"}),
                    ]:
                        session.add(
                            AIUsageLogORM(
                                user_id=user_id,
                                prompt_tokens=100,
                                estimated_cost_usd=Decimal(cost),
                                audit_metadata=metadata,
                            )
                        )
                    await session.flush()
                    aggregate = await SqlAlchemyAdminDashboardRepository(
                        session
                    ).aggregate_ai_usage(since=datetime(2026, 1, 1, tzinfo=UTC))
                    assert aggregate.total_calls == 5
                    assert aggregate.prompt_tokens == 500
                    assert aggregate.estimated_cost_usd == 1.7
                    assert aggregate.unpriced_calls == 1
                    assert aggregate.incomplete_cost_calls == 3
            finally:
                await transaction.rollback()
    finally:
        await engine.dispose()
