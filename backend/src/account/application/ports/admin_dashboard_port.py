"""Driven port for the Admin operations dashboard aggregates (UC-28, FR-ADM-003)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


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


class AdminDashboardRepositoryPort(Protocol):
    async def count_users_by_tier(self) -> UserTierCountsRecord: ...

    async def aggregate_ai_usage(self, *, since: datetime) -> AIUsageAggregateRecord: ...

    async def aggregate_payments(
        self, *, week_since: datetime, month_since: datetime
    ) -> PaymentAggregateRecord: ...
