"""Admin operations dashboard use case (UC-28, FR-ADM-003)."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID

from src.account.application.dtos.admin_dashboard import (
    AdminDailyAIUsageDTO,
    AdminDailyRevenueDTO,
    AdminDailyUsersDTO,
    AdminDashboardAIUsageDTO,
    AdminDashboardHealthDTO,
    AdminDashboardPaymentsDTO,
    AdminDashboardSeriesDTO,
    AdminDashboardUsersDTO,
    AdminOperationsDashboardDTO,
    AdminOutboxHealthDTO,
    AdminServiceCheckDTO,
)
from src.account.application.ports.admin_dashboard_port import AdminDashboardRepositoryPort
from src.account.domain.exceptions.admin_users import AdminUserForbiddenError
from src.shared_kernel.application.uow import AsyncUnitOfWork


def _utc_date_range(*, end_day: date, window_days: int) -> list[date]:
    start_day = end_day - timedelta(days=window_days - 1)
    return [start_day + timedelta(days=offset) for offset in range(window_days)]


class AdminGetOperationsDashboardUseCase:
    def __init__(self, *, repo: AdminDashboardRepositoryPort) -> None:
        self._repo = repo

    async def execute(
        self,
        *,
        acting_user_role: str,
        acting_admin_id: UUID | None = None,
        window_days: int = 30,
        process_uptime_seconds: int = 0,
        now: datetime | None = None,
    ) -> AdminOperationsDashboardDTO:
        if (acting_user_role or "").strip().upper() != "ADMIN":
            raise AdminUserForbiddenError(
                "Chỉ quản trị viên mới có quyền xem bảng điều khiển vận hành."
            )
        if window_days < 1 or window_days > 365:
            raise ValueError("Khoảng thời gian thống kê phải nằm trong khoảng từ 1 đến 365 ngày.")
        current = now or datetime.now(UTC)
        current_utc = (
            current.astimezone(UTC) if current.tzinfo is not None else current.replace(tzinfo=UTC)
        )
        utc_days = _utc_date_range(end_day=current_utc.date(), window_days=window_days)
        series_since = datetime.combine(utc_days[0], time.min, tzinfo=UTC)

        users = await self._repo.count_users_by_tier()
        ai = await self._repo.aggregate_ai_usage(since=current - timedelta(days=window_days))
        pay = await self._repo.aggregate_payments(
            week_since=current - timedelta(days=7),
            month_since=current - timedelta(days=30),
        )
        db_health = await self._repo.check_database_health()
        redis_health = await self._repo.check_redis_health()
        outbox_health = await self._repo.get_outbox_health(now=current_utc)

        ai_daily_rows = await self._repo.aggregate_ai_usage_daily(since=series_since)
        revenue_daily_rows = await self._repo.aggregate_revenue_daily(since=series_since)
        users_daily_rows = await self._repo.aggregate_new_users_daily(since=series_since)

        ai_by_day = {row.day: row for row in ai_daily_rows}
        revenue_by_day = {row.day: row for row in revenue_daily_rows}
        users_by_day = {row.day: row for row in users_daily_rows}

        ai_daily = [
            AdminDailyAIUsageDTO(
                date=day.isoformat(),
                total_calls=ai_by_day[day].total_calls if day in ai_by_day else 0,
                error_calls=ai_by_day[day].error_calls if day in ai_by_day else 0,
                estimated_cost_usd=(
                    round(ai_by_day[day].estimated_cost_usd, 6) if day in ai_by_day else 0.0
                ),
            )
            for day in utc_days
        ]
        revenue_daily = [
            AdminDailyRevenueDTO(
                date=day.isoformat(),
                paid_count=revenue_by_day[day].paid_count if day in revenue_by_day else 0,
                revenue_vnd=revenue_by_day[day].revenue_vnd if day in revenue_by_day else 0,
            )
            for day in utc_days
        ]
        users_daily = [
            AdminDailyUsersDTO(
                date=day.isoformat(),
                new_users=users_by_day[day].new_users if day in users_by_day else 0,
            )
            for day in utc_days
        ]

        # Rate-limited calls are quota policy, not a platform fault: exclude from error count.
        error_calls = ai.failed_calls + ai.timeout_calls
        return AdminOperationsDashboardDTO(
            generated_at=current,
            users=AdminDashboardUsersDTO(
                total_users=users.total_users,
                free_users=users.free_users,
                premium_users=users.premium_users,
                locked_users=users.locked_users,
                premium_ratio=(
                    round(users.premium_users / users.total_users, 4) if users.total_users else None
                ),
            ),
            ai_usage=AdminDashboardAIUsageDTO(
                window_days=window_days,
                total_calls=ai.total_calls,
                success_calls=ai.success_calls,
                failed_calls=ai.failed_calls,
                timeout_calls=ai.timeout_calls,
                rate_limited_calls=ai.rate_limited_calls,
                error_calls=error_calls,
                unread_error_calls=await self._repo.count_unread_ai_errors(
                    acting_admin_id, current - timedelta(days=window_days)
                )
                if acting_admin_id is not None
                else None,
                success_rate=(
                    round(ai.success_calls / ai.total_calls, 4) if ai.total_calls else None
                ),
                prompt_tokens=ai.prompt_tokens,
                completion_tokens=ai.completion_tokens,
                latency_p50_ms=ai.latency_p50_ms,
                latency_p95_ms=ai.latency_p95_ms,
                estimated_cost_usd=ai.estimated_cost_usd,
                unpriced_calls=ai.unpriced_calls,
                incomplete_cost_calls=ai.incomplete_cost_calls,
                cost_completeness_status="INCOMPLETE_LOWER_BOUND"
                if ai.incomplete_cost_calls
                else "COMPLETE",
            ),
            payments=AdminDashboardPaymentsDTO(
                pending=pay.pending,
                paid=pay.paid,
                failed=pay.failed,
                cancelled=pay.cancelled,
                expired=pay.expired,
                revenue_week_vnd=pay.revenue_week_vnd,
                revenue_month_vnd=pay.revenue_month_vnd,
            ),
            health=AdminDashboardHealthDTO(
                process_uptime_seconds=max(0, process_uptime_seconds),
                database=AdminServiceCheckDTO(
                    status=db_health.status,
                    latency_ms=db_health.latency_ms,
                ),
                redis=AdminServiceCheckDTO(
                    status=redis_health.status,
                    latency_ms=redis_health.latency_ms,
                ),
                outbox=AdminOutboxHealthDTO(
                    pending_count=outbox_health.pending_count,
                    failed_count=outbox_health.failed_count,
                    oldest_pending_age_seconds=outbox_health.oldest_pending_age_seconds,
                ),
            ),
            series=AdminDashboardSeriesDTO(
                ai_daily=ai_daily,
                revenue_daily=revenue_daily,
                users_daily=users_daily,
            ),
        )


class AdminAcknowledgeAIErrorsUseCase:
    def __init__(self, repo: AdminDashboardRepositoryPort, uow: AsyncUnitOfWork) -> None:
        self.repo = repo
        self.uow = uow

    async def execute(
        self, *, admin_id: UUID, role: str, window_days: int, before: datetime
    ) -> None:
        if role != "ADMIN":
            raise AdminUserForbiddenError("Chỉ quản trị viên được đánh dấu cảnh báo AI.")
        if before.tzinfo is None or before > datetime.now(UTC) or not 1 <= window_days <= 365:
            raise ValueError("Khoảng thời gian xác nhận không hợp lệ.")
        async with self.uow:
            await self.repo.acknowledge_ai_errors(
                admin_id, before - timedelta(days=window_days), before
            )
            await self.uow.commit()
