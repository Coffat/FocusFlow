"""DTOs for the Admin operations dashboard (UC-28, FR-ADM-003)."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class AdminDashboardUsersDTO(BaseModel):
    total_users: int
    free_users: int
    premium_users: int
    locked_users: int
    premium_ratio: float | None = None


class AdminDashboardAIUsageDTO(BaseModel):
    window_days: int
    total_calls: int
    success_calls: int
    failed_calls: int
    timeout_calls: int
    rate_limited_calls: int
    error_calls: int
    unread_error_calls: int | None = None
    success_rate: float | None = None
    prompt_tokens: int
    completion_tokens: int
    latency_p50_ms: float | None = None
    latency_p95_ms: float | None = None
    estimated_cost_usd: float
    unpriced_calls: int = 0
    incomplete_cost_calls: int = 0
    cost_completeness_status: Literal["COMPLETE", "INCOMPLETE_LOWER_BOUND"] = "COMPLETE"


class AdminDashboardPaymentsDTO(BaseModel):
    pending: int
    paid: int
    failed: int
    cancelled: int
    expired: int
    revenue_week_vnd: int
    revenue_month_vnd: int


class AdminServiceCheckDTO(BaseModel):
    status: Literal["ok", "error"]
    latency_ms: float | None = None


class AdminOutboxHealthDTO(BaseModel):
    pending_count: int
    failed_count: int
    oldest_pending_age_seconds: int | None = None


class AdminDashboardHealthDTO(BaseModel):
    """Live dependency health & process-level uptime since API start."""

    process_uptime_seconds: int
    database: AdminServiceCheckDTO
    redis: AdminServiceCheckDTO
    outbox: AdminOutboxHealthDTO


class AdminDailyAIUsageDTO(BaseModel):
    date: str
    total_calls: int
    error_calls: int
    estimated_cost_usd: float


class AdminDailyRevenueDTO(BaseModel):
    date: str
    paid_count: int
    revenue_vnd: int


class AdminDailyUsersDTO(BaseModel):
    date: str
    new_users: int


class AdminDashboardSeriesDTO(BaseModel):
    ai_daily: list[AdminDailyAIUsageDTO]
    revenue_daily: list[AdminDailyRevenueDTO]
    users_daily: list[AdminDailyUsersDTO]


class AdminOperationsDashboardDTO(BaseModel):
    generated_at: datetime
    users: AdminDashboardUsersDTO
    ai_usage: AdminDashboardAIUsageDTO
    payments: AdminDashboardPaymentsDTO
    health: AdminDashboardHealthDTO
    series: AdminDashboardSeriesDTO
