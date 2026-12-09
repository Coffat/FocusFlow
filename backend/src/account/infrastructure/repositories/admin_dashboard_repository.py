"""Read-only SQL aggregates for the Admin operations dashboard (UC-28)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.account.application.ports.admin_dashboard_port import (
    AIUsageAggregateRecord,
    PaymentAggregateRecord,
    UserTierCountsRecord,
)
from src.account.infrastructure.orm.user_orm import AIUsageLogORM, PaymentTransactionORM, UserORM


def _count_if(condition: Any) -> Any:
    return func.coalesce(func.sum(case((condition, 1), else_=0)), 0)


class SqlAlchemyAdminDashboardRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def count_users_by_tier(self) -> UserTierCountsRecord:
        stmt = select(
            func.count(UserORM.id),
            _count_if(UserORM.tier == "FREE"),
            _count_if(UserORM.tier == "PREMIUM"),
            _count_if(UserORM.is_locked.is_(True)),
        ).where(UserORM.role == "LEARNER")
        row = (await self._session.execute(stmt)).one()
        return UserTierCountsRecord(
            total_users=int(row[0]),
            free_users=int(row[1]),
            premium_users=int(row[2]),
            locked_users=int(row[3]),
        )

    async def aggregate_ai_usage(self, *, since: datetime) -> AIUsageAggregateRecord:
        log = AIUsageLogORM
        cost_status = func.coalesce(log.audit_metadata["cost_status"].astext, "ESTIMATED")
        source = func.coalesce(log.audit_metadata["usage_source"].astext, "GATEWAY_TELEMETRY")
        completeness = func.coalesce(log.audit_metadata["usage_completeness"].astext, "COMPLETE")
        unpriced = and_(
            source != "CACHE",
            or_(
                cost_status == "UNPRICED",
                log.audit_metadata["pricing_version"].astext == "UNPRICED",
            ),
        )
        unknown = or_(
            cost_status == "UNKNOWN",
            completeness == "UNKNOWN",
            and_(
                log.status.in_(["FAILED", "TIMEOUT"]),
                log.prompt_tokens == 0,
                log.completion_tokens == 0,
                source != "CACHE",
            ),
        )
        incomplete = or_(unpriced, unknown, completeness == "PARTIAL")
        stmt = select(
            func.count(log.id),
            _count_if(log.status == "SUCCESS"),
            _count_if(log.status == "FAILED"),
            _count_if(log.status == "TIMEOUT"),
            _count_if(log.status == "RATE_LIMITED"),
            func.coalesce(func.sum(log.prompt_tokens), 0),
            func.coalesce(func.sum(log.completion_tokens), 0),
            func.percentile_cont(0.5).within_group(log.latency_ms),
            func.percentile_cont(0.95).within_group(log.latency_ms),
            func.coalesce(
                func.sum(case((or_(unpriced, unknown), 0), else_=log.estimated_cost_usd)), 0
            ),
            _count_if(unpriced),
            _count_if(incomplete),
        ).where(log.created_at >= since)
        row = (await self._session.execute(stmt)).one()
        return AIUsageAggregateRecord(
            total_calls=int(row[0]),
            success_calls=int(row[1]),
            failed_calls=int(row[2]),
            timeout_calls=int(row[3]),
            rate_limited_calls=int(row[4]),
            prompt_tokens=int(row[5]),
            completion_tokens=int(row[6]),
            latency_p50_ms=float(row[7]) if row[7] is not None else None,
            latency_p95_ms=float(row[8]) if row[8] is not None else None,
            estimated_cost_usd=float(row[9]),
            unpriced_calls=int(row[10]),
            incomplete_cost_calls=int(row[11]),
        )

    async def aggregate_payments(
        self, *, week_since: datetime, month_since: datetime
    ) -> PaymentAggregateRecord:
        tx = PaymentTransactionORM
        paid = tx.status == "PAID"
        stmt = select(
            _count_if(tx.status == "PENDING"),
            _count_if(paid),
            _count_if(tx.status == "FAILED"),
            _count_if(tx.status == "CANCELLED"),
            _count_if(tx.status == "EXPIRED"),
            func.coalesce(
                func.sum(case(((paid) & (tx.paid_at >= week_since), tx.amount_vnd), else_=0)), 0
            ),
            func.coalesce(
                func.sum(case(((paid) & (tx.paid_at >= month_since), tx.amount_vnd), else_=0)), 0
            ),
        )
        row = (await self._session.execute(stmt)).one()
        return PaymentAggregateRecord(
            pending=int(row[0]),
            paid=int(row[1]),
            failed=int(row[2]),
            cancelled=int(row[3]),
            expired=int(row[4]),
            revenue_week_vnd=int(row[5]),
            revenue_month_vnd=int(row[6]),
        )
