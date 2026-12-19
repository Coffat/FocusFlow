"""Driven port for the Admin operations dashboard aggregates (UC-28, FR-ADM-003)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal, Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class UserTierCountsRecord:
    total_users: int
    free_users: int
    premium_users: int
    locked_users: int


@dataclass(frozen=True, slots=True)
class AIUsageAggregateRecord:
    total_calls: int
    success_calls: int
    failed_calls: int
    timeout_calls: int
    rate_limited_calls: int
    prompt_tokens: int
    completion_tokens: int
    latency_p50_ms: float | None
    latency_p95_ms: float | None
    estimated_cost_usd: float
    unpriced_calls: int = 0
    incomplete_cost_calls: int = 0


@dataclass(frozen=True, slots=True)
class PaymentAggregateRecord:
    pending: int
    paid: int
    failed: int
    cancelled: int
    expired: int
    revenue_week_vnd: int
    revenue_month_vnd: int


@dataclass(frozen=True, slots=True)
class ServiceCheckRecord:
    status: Literal["ok", "error"]
    latency_ms: float | None = None


@dataclass(frozen=True, slots=True)
class OutboxHealthRecord:
    pending_count: int
    failed_count: int
    oldest_pending_age_seconds: int | None = None


@dataclass(frozen=True, slots=True)
class DailyAIUsageRecord:
    day: date
    total_calls: int
    error_calls: int
    estimated_cost_usd: float


@dataclass(frozen=True, slots=True)
class DailyRevenueRecord:
    day: date
    paid_count: int
    revenue_vnd: int


@dataclass(frozen=True, slots=True)
class DailyNewUsersRecord:
    day: date
    new_users: int


class AdminDashboardRepositoryPort(Protocol):
    async def count_users_by_tier(self) -> UserTierCountsRecord: ...

    async def aggregate_ai_usage(self, *, since: datetime) -> AIUsageAggregateRecord: ...

    async def aggregate_payments(
        self, *, week_since: datetime, month_since: datetime
    ) -> PaymentAggregateRecord: ...

    async def check_database_health(self) -> ServiceCheckRecord: ...

    async def check_redis_health(self) -> ServiceCheckRecord: ...

    async def get_outbox_health(self, *, now: datetime) -> OutboxHealthRecord: ...

    async def aggregate_ai_usage_daily(self, *, since: datetime) -> list[DailyAIUsageRecord]: ...

    async def aggregate_revenue_daily(self, *, since: datetime) -> list[DailyRevenueRecord]: ...

    async def aggregate_new_users_daily(self, *, since: datetime) -> list[DailyNewUsersRecord]: ...

    async def count_unread_ai_errors(self, admin_id: UUID, since: datetime) -> int: ...

    async def acknowledge_ai_errors(
        self, admin_id: UUID, since: datetime, before: datetime
    ) -> None: ...
