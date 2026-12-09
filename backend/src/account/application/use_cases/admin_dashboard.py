"""Admin operations dashboard use case (UC-28, FR-ADM-003)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from src.account.application.dtos.admin_dashboard import (
    AdminDashboardAIUsageDTO,
    AdminDashboardHealthDTO,
    AdminDashboardPaymentsDTO,
    AdminDashboardUsersDTO,
    AdminOperationsDashboardDTO,
)
from src.account.application.ports.admin_dashboard_port import AdminDashboardRepositoryPort
from src.account.domain.exceptions.admin_users import AdminUserForbiddenError


class AdminGetOperationsDashboardUseCase:
    def __init__(self, *, repo: AdminDashboardRepositoryPort) -> None:
        self._repo = repo

    async def execute(
        self,
        *,
        acting_user_role: str,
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

        users = await self._repo.count_users_by_tier()
        ai = await self._repo.aggregate_ai_usage(since=current - timedelta(days=window_days))
        pay = await self._repo.aggregate_payments(
            week_since=current - timedelta(days=7),
            month_since=current - timedelta(days=30),
        )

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
            health=AdminDashboardHealthDTO(process_uptime_seconds=max(0, process_uptime_seconds)),
        )
