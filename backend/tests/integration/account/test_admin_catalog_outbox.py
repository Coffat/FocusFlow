"""Real PostgreSQL checks with transaction rollback."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from src.account.application.use_cases.admin_plans import default_catalog
from src.account.infrastructure.repositories.admin_outbox_repository import (
    SqlAlchemyAdminOutboxRepository,
)
from src.account.infrastructure.repositories.billing_catalog_repository import (
    SqlAlchemyBillingCatalogRepository,
)
from src.shared_kernel.config import get_settings
from src.shared_kernel.infrastructure.outbox.models import OutboxEventORM


@pytest.mark.asyncio
async def test_ack_preserves_failed_state_payload_other_admins_and_new_failures() -> None:
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            first, second = uuid4(), uuid4()
            old = datetime(1900, 1, 1, tzinfo=UTC)
            cutoff = datetime(1910, 1, 1, tzinfo=UTC)
            recent = datetime(1920, 1, 1, tzinfo=UTC)
            rows = [
                OutboxEventORM(
                    id=uuid4(),
                    aggregate_type="AdminInspectionTest",
                    aggregate_id=uuid4(),
                    event_type="TestDeliveryFailed",
                    status="FAILED",
                    retry_count=3,
                    created_at=old,
                    payload={
                        "business_data": "untouched",
                        "_outbox_meta": {
                            "failure_code": "MAX_RETRIES_EXCEEDED",
                            "last_failed_at": timestamp.isoformat(),
                            "last_error": "RuntimeError: email=private@example.test token=secret",
                        },
                    },
                )
                for timestamp in [old, recent]
            ]
            session.add_all(rows)
            await session.flush()
            repo = SqlAlchemyAdminOutboxRepository(session)
            await repo.acknowledge(first, [rows[0].id])
            await repo.acknowledge_before(second, cutoff)
            for row in rows:
                await session.refresh(row)
                assert row.status == "FAILED" and row.retry_count == 3
                assert row.payload["business_data"] == "untouched"
            assert set(rows[0].payload["_outbox_meta"]["acknowledged_by"]) == {
                str(first),
                str(second),
            }
            assert "acknowledged_by" not in rows[1].payload["_outbox_meta"]
            results = await repo.failures(first, 100, 0)
            assert "secret" not in results.model_dump_json()
            assert "private@example.test" not in results.model_dump_json()
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_catalog_revision_is_immutable_and_persisted() -> None:
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        async with AsyncSession(engine) as session:
            repo = SqlAlchemyBillingCatalogRepository(session)
            current = await repo.current()
            catalog = default_catalog()
            catalog.version = current.version + 1
            catalog.updated_at = datetime.now(UTC)
            catalog.updated_by = uuid4()
            catalog.plans[0].amount_vnd = 123000
            await repo.append(catalog)
            loaded = await repo.current()
            assert loaded.version == catalog.version
            assert loaded.plans[0].amount_vnd == 123000
            assert (await repo.history(1))[0] == loaded
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_purchased_roadmap_cap_and_monthly_quota_survive_catalog_changes() -> None:
    from src.account.infrastructure.adapters.user_query_adapter import SqlAlchemyUserQueryAdapter
    from src.account.infrastructure.orm.user_orm import AIQuotaORM, PaymentTransactionORM, UserORM
    from src.account.infrastructure.repositories.user_repository import SqlAlchemyUserRepository

    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            user_id = uuid4()
            old = datetime(1900, 1, 1, tzinfo=UTC)
            session.add(
                UserORM(
                    id=user_id,
                    email=f"{user_id}@example.test",
                    full_name="Test",
                    password_hash="unused",
                    tier="PREMIUM",
                    role="LEARNER",
                )
            )
            await session.flush()
            session.add(
                PaymentTransactionORM(
                    id=uuid4(),
                    user_id=user_id,
                    transaction_ref=f"test-{uuid4()}",
                    gateway_provider="PAYOS",
                    amount_vnd=129000,
                    currency="VND",
                    status="PAID",
                    paid_at=old,
                    plan_code="PREMIUM_MONTHLY",
                    plan_snapshot={
                        "duration_days": 45,
                        "ai_monthly_limit": 450,
                        "max_active_roadmaps": 25,
                    },
                )
            )
            quota = AIQuotaORM(
                user_id=user_id,
                monthly_limit=450,
                cycle_start=old,
                cycle_end=datetime(1900, 2, 1, tzinfo=UTC),
                used_calls=25,
            )
            session.add(quota)
            await session.flush()
            user = await SqlAlchemyUserQueryAdapter(session).get_user_by_id(user_id)
            assert user is not None and user.max_active_roadmaps == 25
            await SqlAlchemyUserRepository(session).reset_monthly_quotas_batch(
                now=datetime(1901, 1, 1, tzinfo=UTC),
                reset_before=datetime(1900, 12, 1, tzinfo=UTC),
                next_cycle_end=datetime(1901, 2, 1, tzinfo=UTC),
                limit=1,
            )
            assert quota.monthly_limit == 450 and quota.used_calls == 0
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_ai_error_receipts_are_per_admin_and_preserve_audit_metadata() -> None:
    from src.account.infrastructure.orm.user_orm import AIUsageLogORM, UserORM
    from src.account.infrastructure.repositories.admin_dashboard_repository import (
        SqlAlchemyAdminDashboardRepository,
    )

    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            user_id, admin_id, other_admin = uuid4(), uuid4(), uuid4()
            old = datetime(1900, 1, 1, tzinfo=UTC)
            later = datetime(1902, 1, 1, tzinfo=UTC)
            session.add(
                UserORM(
                    id=user_id,
                    email=f"{user_id}@example.test",
                    full_name="Test",
                    password_hash="unused",
                    role="LEARNER",
                )
            )
            await session.flush()
            rows = [
                AIUsageLogORM(
                    user_id=user_id,
                    status="TIMEOUT",
                    created_at=t,
                    audit_metadata={"cost_status": "PARTIAL"},
                )
                for t in [old, later]
            ]
            session.add_all(rows)
            await session.flush()
            repo = SqlAlchemyAdminDashboardRepository(session)
            unread = await repo.count_unread_ai_errors(admin_id, old)
            await repo.acknowledge_ai_errors(admin_id, old, datetime(1901, 1, 1, tzinfo=UTC))
            assert await repo.count_unread_ai_errors(admin_id, old) == unread - 1
            assert await repo.count_unread_ai_errors(other_admin, old) == unread
            for row in rows:
                await session.refresh(row)
                assert row.status == "TIMEOUT" and row.audit_metadata["cost_status"] == "PARTIAL"
            assert str(admin_id) in rows[0].audit_metadata["admin_acknowledged_by"]
            assert "admin_acknowledged_by" not in rows[1].audit_metadata
            await session.rollback()
    finally:
        await engine.dispose()
