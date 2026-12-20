"""Read-only SQL aggregates for the Admin operations dashboard (UC-28)."""

from __future__ import annotations

import time
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

import redis.asyncio as aioredis
from sqlalchemy import and_, case, func, literal, or_, select, text, update
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession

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
from src.account.infrastructure.orm.user_orm import AIUsageLogORM, PaymentTransactionORM, UserORM
from src.shared_kernel.config import get_settings
from src.shared_kernel.infrastructure.outbox.models import OutboxEventORM


def _count_if(condition: Any) -> Any:
    return func.coalesce(func.sum(case((condition, 1), else_=0)), 0)


def _as_utc_date(val: Any) -> date:
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


class SqlAlchemyAdminDashboardRepository:
    def __init__(self, session: AsyncSession, *, redis_url: str | None = None) -> None:
        self._session = session
        self._redis_url = redis_url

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

    async def check_database_health(self) -> ServiceCheckRecord:
        started = time.perf_counter()
        try:
            await self._session.execute(text("SELECT 1"))
            latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
            return ServiceCheckRecord(status="ok", latency_ms=latency_ms)
        except Exception:
            return ServiceCheckRecord(status="error", latency_ms=None)

    async def check_redis_health(self) -> ServiceCheckRecord:
        url = (self._redis_url or get_settings().redis_url or "").strip()
        if not url:
            return ServiceCheckRecord(status="error", latency_ms=None)
        started = time.perf_counter()
        client = aioredis.from_url(url, socket_connect_timeout=2.0, socket_timeout=2.0)
        try:
            pong = await client.ping()
            if not pong:
                return ServiceCheckRecord(status="error", latency_ms=None)
            latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
            return ServiceCheckRecord(status="ok", latency_ms=latency_ms)
        except Exception:
            return ServiceCheckRecord(status="error", latency_ms=None)
        finally:
            try:
                await client.aclose()
            except Exception:
                pass

    async def get_outbox_health(self, *, now: datetime) -> OutboxHealthRecord:
        stmt = select(
            _count_if(OutboxEventORM.status == "PENDING"),
            _count_if(OutboxEventORM.status == "FAILED"),
            func.min(case((OutboxEventORM.status == "PENDING", OutboxEventORM.created_at))),
        )
        row = (await self._session.execute(stmt)).one()
        oldest: datetime | None = row[2]
        age_seconds: int | None = None
        if oldest is not None:
            now_utc = now.astimezone(UTC) if now.tzinfo is not None else now.replace(tzinfo=UTC)
            oldest_utc = (
                oldest.astimezone(UTC) if oldest.tzinfo is not None else oldest.replace(tzinfo=UTC)
            )
            age_seconds = max(0, int((now_utc - oldest_utc).total_seconds()))
        return OutboxHealthRecord(
            pending_count=int(row[0]),
            failed_count=int(row[1]),
            oldest_pending_age_seconds=age_seconds,
        )

    async def aggregate_ai_usage_daily(self, *, since: datetime) -> list[DailyAIUsageRecord]:
        log = AIUsageLogORM
        day_col = func.date(func.timezone("UTC", log.created_at))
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
        stmt = (
            select(
                day_col.label("day"),
                func.count(log.id),
                _count_if(log.status.in_(["FAILED", "TIMEOUT"])),
                func.coalesce(
                    func.sum(case((or_(unpriced, unknown), 0), else_=log.estimated_cost_usd)), 0
                ),
            )
            .where(log.created_at >= since)
            .group_by(day_col)
            .order_by(day_col.asc())
        )
        rows = (await self._session.execute(stmt)).all()
        return [
            DailyAIUsageRecord(
                day=_as_utc_date(row[0]),
                total_calls=int(row[1]),
                error_calls=int(row[2]),
                estimated_cost_usd=float(row[3]),
            )
            for row in rows
        ]

    async def aggregate_revenue_daily(self, *, since: datetime) -> list[DailyRevenueRecord]:
        tx = PaymentTransactionORM
        day_col = func.date(func.timezone("UTC", tx.paid_at))
        stmt = (
            select(
                day_col.label("day"),
                func.count(tx.id),
                func.coalesce(func.sum(tx.amount_vnd), 0),
            )
            .where(tx.status == "PAID", tx.paid_at.is_not(None), tx.paid_at >= since)
            .group_by(day_col)
            .order_by(day_col.asc())
        )
        rows = (await self._session.execute(stmt)).all()
        return [
            DailyRevenueRecord(
                day=_as_utc_date(row[0]),
                paid_count=int(row[1]),
                revenue_vnd=int(row[2]),
            )
            for row in rows
        ]

    async def aggregate_new_users_daily(self, *, since: datetime) -> list[DailyNewUsersRecord]:
        day_col = func.date(func.timezone("UTC", UserORM.created_at))
        stmt = (
            select(
                day_col.label("day"),
                func.count(UserORM.id),
            )
            .where(UserORM.role == "LEARNER", UserORM.created_at >= since)
            .group_by(day_col)
            .order_by(day_col.asc())
        )
        rows = (await self._session.execute(stmt)).all()
        return [
            DailyNewUsersRecord(
                day=_as_utc_date(row[0]),
                new_users=int(row[1]),
            )
            for row in rows
        ]

    async def count_unread_ai_errors(self, admin_id: UUID, since: datetime) -> int:
        log = AIUsageLogORM
        return int(
            await self._session.scalar(
                select(func.count(log.id)).where(
                    log.created_at >= since,
                    log.status.in_(["FAILED", "TIMEOUT"]),
                    log.audit_metadata["admin_acknowledged_by"][str(admin_id)].astext.is_(None),
                )
            )
            or 0
        )

    async def acknowledge_ai_errors(
        self, admin_id: UUID, since: datetime, before: datetime
    ) -> None:
        log = AIUsageLogORM
        metadata = func.coalesce(log.audit_metadata, literal({}, type_=JSONB))
        seen = func.coalesce(log.audit_metadata["admin_acknowledged_by"], literal({}, type_=JSONB))
        await self._session.execute(
            update(log)
            .where(
                log.created_at >= since,
                log.created_at <= before,
                log.status.in_(["FAILED", "TIMEOUT"]),
            )
            .values(
                audit_metadata=metadata.op("||")(
                    func.jsonb_build_object(
                        "admin_acknowledged_by",
                        seen.op("||")(func.jsonb_build_object(str(admin_id), True)),
                    )
                )
            )
        )
        await self._session.flush()
