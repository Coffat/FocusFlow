"""Unit tests for the Admin operations dashboard use case (UC-28)."""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta

import pytest

from src.account.application.ports.admin_dashboard_port import (
    AIUsageAggregateRecord,
    DailyAIUsageRecord,
    DailyNewUsersRecord,
    DailyRevenueRecord,
    OutboxHealthRecord,
    PaymentAggregateRecord,
    ServiceCheckRecord,
    UserTierCountsRecord,
)
from src.account.application.use_cases.admin_dashboard import AdminGetOperationsDashboardUseCase
from src.account.domain.exceptions.admin_users import AdminUserForbiddenError

NOW = datetime(2026, 12, 3, 14, 30, tzinfo=UTC)


class _FakeRepo:
    def __init__(
        self,
        *,
        users: int = 10,
        calls: int = 0,
        db_ok: bool = True,
        redis_ok: bool = True,
        ai_daily: list[DailyAIUsageRecord] | None = None,
        revenue_daily: list[DailyRevenueRecord] | None = None,
        users_daily: list[DailyNewUsersRecord] | None = None,
    ) -> None:
        self._users = users
        self._calls = calls
        self._db_ok = db_ok
        self._redis_ok = redis_ok
        self._ai_daily = ai_daily or []
        self._revenue_daily = revenue_daily or []
        self._users_daily = users_daily or []
        self.ai_since: datetime | None = None
        self.pay_args: tuple[datetime, datetime] | None = None

    async def count_users_by_tier(self) -> UserTierCountsRecord:
        return UserTierCountsRecord(self._users, self._users - 2, 2, 1)

    async def aggregate_ai_usage(self, *, since: datetime) -> AIUsageAggregateRecord:
        self.ai_since = since
        c = self._calls
        return AIUsageAggregateRecord(
            c,
            c - 2 if c else 0,
            1 if c else 0,
            1 if c else 0,
            3,
            100,
            50,
            120.0 if c else None,
            900.0 if c else None,
            1.5,
        )

    async def aggregate_payments(
        self, *, week_since: datetime, month_since: datetime
    ) -> PaymentAggregateRecord:
        self.pay_args = (week_since, month_since)
        return PaymentAggregateRecord(1, 2, 3, 4, 5, 100_000, 300_000)

    async def check_database_health(self) -> ServiceCheckRecord:
        return ServiceCheckRecord(
            status="ok" if self._db_ok else "error", latency_ms=2.5 if self._db_ok else None
        )

    async def check_redis_health(self) -> ServiceCheckRecord:
        return ServiceCheckRecord(
            status="ok" if self._redis_ok else "error", latency_ms=1.1 if self._redis_ok else None
        )

    async def get_outbox_health(self, *, now: datetime) -> OutboxHealthRecord:
        return OutboxHealthRecord(pending_count=2, failed_count=1, oldest_pending_age_seconds=45)

    async def aggregate_ai_usage_daily(self, *, since: datetime) -> list[DailyAIUsageRecord]:
        return list(self._ai_daily)

    async def aggregate_revenue_daily(self, *, since: datetime) -> list[DailyRevenueRecord]:
        return list(self._revenue_daily)

    async def aggregate_new_users_daily(self, *, since: datetime) -> list[DailyNewUsersRecord]:
        return list(self._users_daily)


def _run(repo: _FakeRepo, role: str = "ADMIN", **kw):
    uc = AdminGetOperationsDashboardUseCase(repo=repo)
    return asyncio.run(uc.execute(acting_user_role=role, now=NOW, **kw))


def test_non_admin_forbidden() -> None:
    with pytest.raises(AdminUserForbiddenError):
        _run(_FakeRepo(), role="LEARNER")


def test_aggregates_and_ratios() -> None:
    repo = _FakeRepo(
        users=10,
        calls=10,
        ai_daily=[
            DailyAIUsageRecord(
                day=date(2026, 12, 1), total_calls=5, error_calls=1, estimated_cost_usd=0.42
            )
        ],
        revenue_daily=[
            DailyRevenueRecord(day=date(2026, 12, 3), paid_count=2, revenue_vnd=198_000)
        ],
        users_daily=[DailyNewUsersRecord(day=date(2026, 11, 27), new_users=3)],
    )
    dto = _run(repo, window_days=7, process_uptime_seconds=42)
    assert dto.users.premium_ratio == 0.2
    assert dto.ai_usage.success_rate == 0.8
    assert dto.ai_usage.error_calls == 2  # failed + timeout, rate-limited excluded
    assert dto.payments.revenue_month_vnd == 300_000
    assert dto.health.process_uptime_seconds == 42
    assert dto.health.database.status == "ok"
    assert dto.health.database.latency_ms == 2.5
    assert dto.health.redis.status == "ok"
    assert dto.health.redis.latency_ms == 1.1
    assert dto.health.outbox.pending_count == 2
    assert dto.health.outbox.failed_count == 1
    assert dto.health.outbox.oldest_pending_age_seconds == 45
    assert repo.ai_since == NOW - timedelta(days=7)
    assert repo.pay_args == (NOW - timedelta(days=7), NOW - timedelta(days=30))

    # Daily series fills all 7 UTC dates continuously from 2026-11-27 to 2026-12-03
    assert [p.date for p in dto.series.ai_daily] == [
        "2026-11-27",
        "2026-11-28",
        "2026-11-29",
        "2026-11-30",
        "2026-12-01",
        "2026-12-02",
        "2026-12-03",
    ]
    assert dto.series.ai_daily[4].total_calls == 5
    assert dto.series.ai_daily[4].error_calls == 1
    assert dto.series.ai_daily[4].estimated_cost_usd == 0.42
    assert dto.series.ai_daily[0].total_calls == 0
    assert dto.series.revenue_daily[-1].paid_count == 2
    assert dto.series.revenue_daily[-1].revenue_vnd == 198_000
    assert dto.series.revenue_daily[0].revenue_vnd == 0
    assert dto.series.users_daily[0].new_users == 3
    assert dto.series.users_daily[-1].new_users == 0


def test_health_degraded_redis_error() -> None:
    dto = _run(_FakeRepo(redis_ok=False), window_days=1)
    assert dto.health.database.status == "ok"
    assert dto.health.redis.status == "error"
    assert dto.health.redis.latency_ms is None
    assert len(dto.series.ai_daily) == 1
    assert dto.series.ai_daily[0].date == "2026-12-03"


def test_empty_data_has_null_ratios() -> None:
    dto = _run(_FakeRepo(users=0, calls=0))
    assert dto.users.premium_ratio is None
    assert dto.ai_usage.success_rate is None
    assert dto.ai_usage.latency_p95_ms is None


def test_invalid_window_rejected() -> None:
    with pytest.raises(ValueError):
        _run(_FakeRepo(), window_days=0)


@pytest.mark.asyncio
async def test_unknown_prices_are_visible_as_incomplete_dashboard_costs() -> None:
    from unittest.mock import AsyncMock

    repo = _FakeRepo(calls=4)
    repo.aggregate_ai_usage = AsyncMock(
        return_value=AIUsageAggregateRecord(
            total_calls=4,
            success_calls=4,
            failed_calls=0,
            timeout_calls=0,
            rate_limited_calls=0,
            prompt_tokens=400,
            completion_tokens=100,
            latency_p50_ms=10,
            latency_p95_ms=20,
            estimated_cost_usd=1.5,
            unpriced_calls=2,
            incomplete_cost_calls=3,
        )
    )
    dto = await AdminGetOperationsDashboardUseCase(repo=repo).execute(
        acting_user_role="ADMIN", now=NOW
    )
    assert dto.ai_usage.cost_completeness_status == "INCOMPLETE_LOWER_BOUND"
    assert dto.ai_usage.unpriced_calls == 2
    assert dto.ai_usage.incomplete_cost_calls == 3
    assert dto.ai_usage.estimated_cost_usd == 1.5
