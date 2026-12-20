import re
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.account.application.use_cases.admin_outbox import (
    AdminOutboxFailureDTO,
    AdminOutboxFailuresDTO,
)
from src.shared_kernel.infrastructure.outbox.models import OutboxEventORM
from src.shared_kernel.infrastructure.outbox.repository import SqlAlchemyOutboxRepository


class SqlAlchemyAdminOutboxRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def failures(self, admin_id: UUID, limit: int, offset: int) -> AdminOutboxFailuresDTO:
        snapshot_at = datetime.now(UTC)
        seen = OutboxEventORM.payload["_outbox_meta"]["acknowledged_by"][str(admin_id)]
        unread = seen.astext.is_(None)
        failed = OutboxEventORM.status == "FAILED"
        total = int(
            await self.session.scalar(
                select(func.count()).select_from(OutboxEventORM).where(failed)
            )
            or 0
        )
        unread_count = int(
            await self.session.scalar(
                select(func.count()).select_from(OutboxEventORM).where(failed, unread)
            )
            or 0
        )
        rows = await self.session.scalars(
            select(OutboxEventORM)
            .where(failed)
            .order_by(OutboxEventORM.created_at.desc(), OutboxEventORM.id.desc())
            .limit(limit)
            .offset(offset)
        )
        items = []
        for row in rows:
            meta = row.payload.get("_outbox_meta", {})
            if not isinstance(meta, dict):
                meta = {}
            # Raw exception messages and payloads can contain credentials or learner data.
            match = re.match(
                r"^([A-Za-z][A-Za-z0-9_]{0,79}(?:Error|Exception)):",
                str(meta.get("last_error", "")),
            )
            code = str(meta.get("failure_code", "UNKNOWN"))
            if code not in {"NO_HANDLER_REGISTERED", "MAX_RETRIES_EXCEEDED", "DISPATCH_FAILED"}:
                code = "UNKNOWN"
            acknowledged_by = meta.get("acknowledged_by", {})
            items.append(
                AdminOutboxFailureDTO(
                    id=row.id,
                    event_type=row.event_type,
                    retry_count=row.retry_count,
                    created_at=row.created_at,
                    failure_code=code,
                    error_type=match.group(1) if match else None,
                    correlation_id=row.correlation_id,
                    acknowledged=isinstance(acknowledged_by, dict)
                    and str(admin_id) in acknowledged_by,
                )
            )
        return AdminOutboxFailuresDTO(
            items=items, total=total, unread_count=unread_count, snapshot_at=snapshot_at
        )

    async def acknowledge(self, admin_id: UUID, event_ids: list[UUID]) -> None:
        await SqlAlchemyOutboxRepository(self.session).acknowledge_failures(admin_id, event_ids)

    async def acknowledge_before(self, admin_id: UUID, before: datetime) -> None:
        await SqlAlchemyOutboxRepository(self.session).acknowledge_failures_before(admin_id, before)
