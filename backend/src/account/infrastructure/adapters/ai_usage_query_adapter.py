"""Read-only SQL adapter for cross-context AI usage summary queries (`ai_usage_logs`)."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.account.infrastructure.orm.user_orm import AIUsageLogORM
from src.account.public_api import AICallSummarySnapshotDTO


def _count_if(condition: Any) -> Any:
    return func.coalesce(func.sum(case((condition, 1), else_=0)), 0)


class SqlAlchemyAIUsageQueryAdapter:
    """Implements `AIUsageQueryPort` exposed via `src.account.public_api`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_ai_call_summary(
        self,
        *,
        user_id: UUID | None = None,
        roadmap_id: UUID | None = None,
        since: datetime | None = None,
    ) -> AICallSummarySnapshotDTO:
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

        filters: list[Any] = []
        if since is not None:
            filters.append(log.created_at >= since)
        if user_id is not None:
            filters.append(log.user_id == user_id)
        if roadmap_id is not None:
            # `ai_usage_logs` does not have a dedicated roadmap_id column; match audit_metadata if present.
            filters.append(log.audit_metadata["roadmap_id"].astext == str(roadmap_id))

        stmt = select(
            func.count(log.id),
            _count_if(log.status == "SUCCESS"),
            _count_if(log.status == "FAILED"),
            _count_if(log.status == "TIMEOUT"),
            _count_if(log.status == "RATE_LIMITED"),
            func.coalesce(func.sum(log.prompt_tokens), 0),
            func.coalesce(func.sum(log.completion_tokens), 0),
            func.coalesce(
                func.sum(case((or_(unpriced, unknown), 0), else_=log.estimated_cost_usd)), 0
            ),
            _count_if(unpriced),
            _count_if(incomplete),
        )
        if filters:
            stmt = stmt.where(*filters)

        row = (await self._session.execute(stmt)).one()
        incomplete_calls = int(row[9])
        return AICallSummarySnapshotDTO(
            total_calls=int(row[0]),
            success_calls=int(row[1]),
            failed_calls=int(row[2]),
            timeout_calls=int(row[3]),
            rate_limited_calls=int(row[4]),
            prompt_tokens=int(row[5]),
            completion_tokens=int(row[6]),
            estimated_cost_usd=float(row[7]),
            unpriced_calls=int(row[8]),
            incomplete_cost_calls=incomplete_calls,
            cost_completeness_status="INCOMPLETE_LOWER_BOUND" if incomplete_calls else "COMPLETE",
        )
