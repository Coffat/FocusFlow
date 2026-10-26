from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ScheduleChangeLogItemDTO:
    """Read-only projection of a schedule_change_logs row for learner timeline display."""

    id: UUID
    roadmap_id: UUID
    roadmap_title: str
    schedule_id: UUID | None
    task_id: UUID | None
    trigger_type: str
    action_type: str
    reason: str | None
    affected_tasks_count: int
    total_shifted_minutes: int
    diff_payload: dict[str, Any] = field(default_factory=dict)
    disruption_category: str | None = None
    counts_toward_budget: bool = True
    created_at: datetime = field(default_factory=lambda: datetime.min)


@dataclass(frozen=True, slots=True)
class ActivePauseItemDTO:
    """Read-only projection of an active pause_records row for a learner's roadmap."""

    id: UUID
    roadmap_id: UUID
    roadmap_title: str
    pause_start_date: date
    pause_end_date: date
    shifted_days: int
    reason: str | None
    status: str = "ACTIVE"
    created_at: datetime | None = None
    updated_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class ScheduleChangeHistoryDTO:
    """Aggregated schedule change history & active pause state for a learner."""

    items: list[ScheduleChangeLogItemDTO] = field(default_factory=list)
    active_pauses: list[ActivePauseItemDTO] = field(default_factory=list)


class ScheduleChangeHistoryQueryPort(Protocol):
    """Read-only query port for listing schedule change logs and active pauses."""

    async def list_schedule_change_logs(
        self,
        roadmap_ids: Sequence[UUID],
        *,
        limit: int = 30,
    ) -> list[ScheduleChangeLogItemDTO]: ...

    async def list_active_pauses(
        self,
        roadmap_ids: Sequence[UUID],
    ) -> list[ActivePauseItemDTO]: ...
