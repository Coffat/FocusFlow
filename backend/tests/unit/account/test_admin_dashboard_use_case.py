"""Unit tests for the Admin operations dashboard use case (UC-28)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from src.account.application.ports.admin_dashboard_port import (
    AIUsageAggregateRecord,
    PaymentAggregateRecord,
    UserTierCountsRecord,
)
from src.account.application.use_cases.admin_dashboard import AdminGetOperationsDashboardUseCase
from src.account.domain.exceptions.admin_users import AdminUserForbiddenError

NOW = datetime(2026, 12, 3, tzinfo=UTC)


class _FakeRepo:
    def __init__(self, *, users: int = 10, calls: int = 0) -> None:
        self._users = users
        self._calls = calls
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


def _run(repo: _FakeRepo, role: str = "ADMIN", **kw):
    uc = AdminGetOperationsDashboardUseCase(repo=repo)
    return asyncio.run(uc.execute(acting_user_role=role, now=NOW, **kw))


def test_non_admin_forbidden() -> None:
    with pytest.raises(AdminUserForbiddenError):
        _run(_FakeRepo(), role="LEARNER")


def test_aggregates_and_ratios() -> None:
    repo = _FakeRepo(users=10, calls=10)
    dto = _run(repo, window_days=7, process_uptime_seconds=42)
    assert dto.users.premium_ratio == 0.2
    assert dto.ai_usage.success_rate == 0.8
    assert dto.ai_usage.error_calls == 2  # failed + timeout, rate-limited excluded
    assert dto.payments.revenue_month_vnd == 300_000
    assert dto.health.process_uptime_seconds == 42
    assert repo.ai_since == NOW - timedelta(days=7)
    assert repo.pay_args == (NOW - timedelta(days=7), NOW - timedelta(days=30))


def test_empty_data_has_null_ratios() -> None:
    dto = _run(_FakeRepo(users=0, calls=0))
    assert dto.users.premium_ratio is None
    assert dto.ai_usage.success_rate is None
    assert dto.ai_usage.latency_p95_ms is None


def test_invalid_window_rejected() -> None:
    with pytest.raises(ValueError):
        _run(_FakeRepo(), window_days=0)
