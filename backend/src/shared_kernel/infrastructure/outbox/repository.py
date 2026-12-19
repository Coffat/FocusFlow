from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import DateTime, Text, cast, func, literal, select, update
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.shared_kernel.application.event_bus import OutboxRepositoryPort
from src.shared_kernel.domain.events import DomainEvent
from src.shared_kernel.infrastructure.outbox.models import OutboxEventORM, ProcessedEventORM
from src.shared_kernel.logging import correlation_id_ctx


class SqlAlchemyOutboxRepository(OutboxRepositoryPort):
    """SQLAlchemy implementation of `OutboxRepositoryPort` & `processed_events` deduplication."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add_events(self, events: Sequence[DomainEvent]) -> None:
        corr_id = correlation_id_ctx.get()
        for event in events:
            entry = OutboxEventORM(
                id=event.event_id,
                aggregate_type=event.aggregate_type,
                aggregate_id=event.aggregate_id,
                event_type=event.event_type,
                payload=event.to_payload(),
                correlation_id=corr_id,
            )
            self._session.add(entry)
        await self._session.flush()

    async def is_event_processed(self, event_id: UUID, consumer_name: str) -> bool:
        stmt = select(ProcessedEventORM.event_id).where(
            ProcessedEventORM.event_id == event_id,
            ProcessedEventORM.handler_name == consumer_name,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none() is not None

    async def mark_event_processed(self, event_id: UUID, consumer_name: str) -> None:
        stmt = (
            pg_insert(ProcessedEventORM)
            .values(
                event_id=event_id,
                handler_name=consumer_name,
                processed_at=datetime.now(UTC),
            )
            .on_conflict_do_nothing(
                index_elements=["event_id", "handler_name"],
            )
        )
        await self._session.execute(stmt)
        await self._session.flush()

    async def list_unprocessed_events(
        self,
        *,
        event_type: str,
        consumer_name: str,
        limit: int = 50,
    ) -> list[OutboxEventORM]:
        processed_subq = select(ProcessedEventORM.event_id).where(
            ProcessedEventORM.handler_name == consumer_name
        )
        stmt = (
            select(OutboxEventORM)
            .where(
                OutboxEventORM.event_type == event_type,
                OutboxEventORM.id.not_in(processed_subq),
            )
            .order_by(OutboxEventORM.created_at.asc())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def acknowledge_failures(self, admin_id: UUID, event_ids: list[UUID]) -> None:
        """Lock and merge metadata so acknowledgements from different admins are preserved."""
        rows = await self._session.scalars(
            select(OutboxEventORM)
            .where(OutboxEventORM.id.in_(event_ids), OutboxEventORM.status == "FAILED")
            .order_by(OutboxEventORM.id)
            .with_for_update()
        )
        for row in rows:
            meta = row.payload.get("_outbox_meta", {})
            meta = dict(meta) if isinstance(meta, dict) else {}
            seen = meta.get("acknowledged_by", {})
            seen = dict(seen) if isinstance(seen, dict) else {}
            seen[str(admin_id)] = True
            row.payload = {**row.payload, "_outbox_meta": {**meta, "acknowledged_by": seen}}
        await self._session.flush()

    async def acknowledge_failures_before(self, admin_id: UUID, before: datetime) -> None:
        # One atomic JSON merge; exclude failures arriving after the reviewed snapshot.
        meta = func.coalesce(OutboxEventORM.payload["_outbox_meta"], literal({}, type_=JSONB))
        seen = func.coalesce(
            OutboxEventORM.payload["_outbox_meta"]["acknowledged_by"], literal({}, type_=JSONB)
        )
        merged = meta.op("||")(
            func.jsonb_build_object(
                "acknowledged_by", seen.op("||")(func.jsonb_build_object(str(admin_id), True))
            )
        )
        await self._session.execute(
            update(OutboxEventORM)
            .where(
                OutboxEventORM.status == "FAILED",
                func.coalesce(
                    cast(
                        OutboxEventORM.payload["_outbox_meta"]["last_failed_at"].astext,
                        DateTime(timezone=True),
                    ),
                    OutboxEventORM.created_at,
                )
                <= before,
            )
            .values(
                payload=func.jsonb_set(
                    OutboxEventORM.payload, cast(["_outbox_meta"], ARRAY(Text)), merged
                )
            )
        )
        await self._session.flush()
