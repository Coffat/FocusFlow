from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.planning.application.ports.schedule_change_history_port import (
    ActivePauseItemDTO,
    ScheduleChangeHistoryQueryPort,
    ScheduleChangeLogItemDTO,
)


def _as_uuid(value: Any) -> UUID:
    if isinstance(value, UUID):
        return value
    return UUID(str(value))


def _as_optional_uuid(value: Any) -> UUID | None:
    if value is None:
        return None
    return _as_uuid(value)


def _as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return dict(value)
    if isinstance(value, str) and value.strip():
        try:
            parsed = json.loads(value)
            if isinstance(parsed, dict):
                return dict(parsed)
        except ValueError:
            return {}
    return {}


def _as_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def _as_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    parsed = datetime.fromisoformat(str(value))
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def _as_optional_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    return _as_datetime(value)


class SqlAlchemyScheduleChangeHistoryRepository(ScheduleChangeHistoryQueryPort):
    """Read-only SQLAlchemy query adapter for `schedule_change_logs` and active `pause_records`.

    Only queries rows matching already-authorized `roadmap_ids` (no cross-context ORM imports or JOINs).
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_schedule_change_logs(
        self,
        roadmap_ids: Sequence[UUID],
        *,
        limit: int = 30,
    ) -> list[ScheduleChangeLogItemDTO]:
        unique_ids = list(dict.fromkeys(roadmap_ids))
        if not unique_ids:
            return []

        stmt = text(
            """
            SELECT
                id,
                roadmap_id,
                schedule_id,
                task_id,
                trigger_type,
                reason,
                affected_tasks_count,
                total_shifted_minutes,
                diff_payload,
                disruption_category,
                counts_toward_budget,
                created_at
            FROM schedule_change_logs
            WHERE roadmap_id IN :roadmap_ids
            ORDER BY created_at DESC, id DESC
            LIMIT :limit_rows
            """
        ).bindparams(bindparam("roadmap_ids", expanding=True))

        result = await self._session.execute(
            stmt,
            {
                "roadmap_ids": unique_ids,
                "limit_rows": max(1, min(100, int(limit))),
            },
        )
        rows = result.mappings().all()

        items: list[ScheduleChangeLogItemDTO] = []
        for row in rows:
            payload = _as_dict(row.get("diff_payload"))
            trigger_type = str(row["trigger_type"])
            raw_original = payload.get("original_trigger_type")
            action_type = (
                str(raw_original).strip().upper()
                if isinstance(raw_original, str) and raw_original.strip()
                else trigger_type
            )
            raw_counts = row.get("counts_toward_budget")
            counts_toward_budget = True if raw_counts is None else bool(raw_counts)

            items.append(
                ScheduleChangeLogItemDTO(
                    id=_as_uuid(row["id"]),
                    roadmap_id=_as_uuid(row["roadmap_id"]),
                    roadmap_title="",
                    schedule_id=_as_optional_uuid(row.get("schedule_id")),
                    task_id=_as_optional_uuid(row.get("task_id")),
                    trigger_type=trigger_type,
                    action_type=action_type,
                    reason=str(row["reason"]) if row.get("reason") is not None else None,
                    affected_tasks_count=int(row.get("affected_tasks_count") or 0),
                    total_shifted_minutes=int(row.get("total_shifted_minutes") or 0),
                    diff_payload=payload,
                    disruption_category=(
                        str(row["disruption_category"])
                        if row.get("disruption_category") is not None
                        else None
                    ),
                    counts_toward_budget=counts_toward_budget,
                    created_at=_as_datetime(row["created_at"]),
                )
            )
        return items

    async def list_active_pauses(
        self,
        roadmap_ids: Sequence[UUID],
    ) -> list[ActivePauseItemDTO]:
        unique_ids = list(dict.fromkeys(roadmap_ids))
        if not unique_ids:
            return []

        stmt = text(
            """
            SELECT
                id,
                roadmap_id,
                pause_start_date,
                pause_end_date,
                shifted_days,
                reason,
                status,
                created_at,
                updated_at
            FROM pause_records
            WHERE roadmap_id IN :roadmap_ids
              AND status = 'ACTIVE'
            ORDER BY created_at DESC, id DESC
            """
        ).bindparams(bindparam("roadmap_ids", expanding=True))

        result = await self._session.execute(
            stmt,
            {"roadmap_ids": unique_ids},
        )
        rows = result.mappings().all()

        return [
            ActivePauseItemDTO(
                id=_as_uuid(row["id"]),
                roadmap_id=_as_uuid(row["roadmap_id"]),
                roadmap_title="",
                pause_start_date=_as_date(row["pause_start_date"]),
                pause_end_date=_as_date(row["pause_end_date"]),
                shifted_days=int(row.get("shifted_days") or 1),
                reason=str(row["reason"]) if row.get("reason") is not None else None,
                status=str(row.get("status") or "ACTIVE"),
                created_at=_as_optional_datetime(row.get("created_at")),
                updated_at=_as_optional_datetime(row.get("updated_at")),
            )
            for row in rows
        ]
