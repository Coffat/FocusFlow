from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from uuid import UUID

from src.shared_kernel.domain.base import AggregateRoot, generate_uuid7

_EPOCH_DATE: date = date(1970, 1, 1)
_UTC_EPOCH: datetime = datetime(1970, 1, 1, tzinfo=UTC)


@dataclass
class ScheduleBlock(AggregateRoot):
    """Domain model representing a scheduled study time block (UC-17 / UC-18)."""

    roadmap_id: UUID = field(default_factory=generate_uuid7)
    official_schedule_id: UUID = field(default_factory=generate_uuid7)
    task_id: UUID | None = None
    sequence_in_task: int = 1
    block_type: str = "STUDY"  # STUDY, BUFFER, REVISION, RECOVERY
    block_date: date = field(default_factory=lambda: _EPOCH_DATE)
    start_time: datetime = field(default_factory=lambda: _UTC_EPOCH)
    end_time: datetime = field(default_factory=lambda: _UTC_EPOCH)
    scheduled_duration_minutes: int = 30
    is_protected: bool = False
    status: str = "PLANNED"  # PLANNED, COMPLETED, MISSED, RESCHEDULED, CANCELLED
    external_calendar_event_id: str | None = None
    etag: str | None = None
    sync_status: str = "SYNCED"  # PENDING_SYNC, SYNCED, PENDING_REVIEW, EXTERNAL_DELETED
    last_synced_at: datetime | None = None
    placement_rationale: str | None = None
    created_at: datetime = field(default_factory=lambda: _UTC_EPOCH)
    updated_at: datetime = field(default_factory=lambda: _UTC_EPOCH)

    def mark_synced(
        self,
        event_id: str,
        etag: str | None = None,
        synced_at: datetime | None = None,
        now: datetime | None = None,
    ) -> None:
        self.external_calendar_event_id = event_id
        if etag is not None:
            self.etag = etag
        self.sync_status = "SYNCED"
        effective_now = now or synced_at or self.updated_at
        self.last_synced_at = synced_at or effective_now
        self.updated_at = effective_now

    def mark_pending_review(
        self,
        etag: str | None = None,
        now: datetime | None = None,
    ) -> None:
        if etag is not None:
            self.etag = etag
        self.sync_status = "PENDING_REVIEW"
        effective_now = now or self.updated_at
        self.last_synced_at = effective_now
        self.updated_at = effective_now

    def mark_external_deleted(self, now: datetime | None = None) -> None:
        self.sync_status = "EXTERNAL_DELETED"
        effective_now = now or self.updated_at
        self.last_synced_at = effective_now
        self.updated_at = effective_now

    def is_echo(self, external_start: datetime, external_end: datetime) -> bool:
        """Content & Version Echo Check: verify if external event times match internal block times."""

        def to_utc(dt: datetime) -> datetime:
            return dt if dt.tzinfo else dt.replace(tzinfo=UTC)

        return (
            abs((to_utc(external_start) - to_utc(self.start_time)).total_seconds()) < 1.0
            and abs((to_utc(external_end) - to_utc(self.end_time)).total_seconds()) < 1.0
        )
