from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from enum import StrEnum
from uuid import UUID

from src.planning.domain.exceptions.planning_exceptions import (
    ActiveRoadmapLimitExceededError,
    InvalidRoadmapStateTransitionError,
    PlanningDomainError,
    RescheduleBudgetExhaustedError,
)
from src.shared_kernel.domain.base import AggregateRoot, generate_uuid7

FREE_MAX_ACTIVE_ROADMAPS: int = 3
PREMIUM_MAX_ACTIVE_ROADMAPS: int = 15
_UTC_EPOCH: datetime = datetime(1970, 1, 1, tzinfo=UTC)


class RoadmapStatus(StrEnum):
    INITIALIZED = "INITIALIZED"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    ARCHIVED = "ARCHIVED"


def get_max_active_roadmaps_for_tier(tier: str) -> int:
    normalized = (tier or "FREE").strip().upper()
    if normalized in ("PREMIUM", "PRO"):
        return PREMIUM_MAX_ACTIVE_ROADMAPS
    return FREE_MAX_ACTIVE_ROADMAPS


@dataclass
class Roadmap(AggregateRoot):
    """Roadmap aggregate root enforcing SRS state machine & OS-02 tier limits."""

    user_id: UUID = field(default_factory=generate_uuid7)
    goal_id: UUID = field(default_factory=generate_uuid7)
    title: str = ""
    description: str | None = None
    status: RoadmapStatus = RoadmapStatus.INITIALIZED
    start_date: date | None = None
    target_date: date | None = None
    weekly_reschedule_budget: int = 3
    weekly_reschedule_used: int = 0
    budget_week_start: date | None = None
    last_study_activity_at: datetime | None = None
    reset_ritual_count: int = 0
    planning_metadata: dict[str, object] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.min)
    updated_at: datetime = field(default_factory=lambda: datetime.min)

    def __post_init__(self) -> None:
        if isinstance(self.status, str):
            self.status = RoadmapStatus(self.status)
        if not self.title or not self.title.strip():
            raise PlanningDomainError(
                message="Tiêu đề lộ trình không được để trống.",
                code="INVALID_ROADMAP_TITLE",
            )
        self.title = self.title.strip()
        self.weekly_reschedule_budget = max(0, int(self.weekly_reschedule_budget))
        self.weekly_reschedule_used = max(0, int(self.weekly_reschedule_used))
        if (
            self.start_date is not None
            and self.target_date is not None
            and self.target_date < self.start_date
        ):
            raise PlanningDomainError(
                message="Ngày mục tiêu phải sau hoặc bằng ngày bắt đầu.",
                code="INVALID_ROADMAP_DATE_RANGE",
            )

    @property
    def weekly_reschedule_remaining(self) -> int:
        return max(0, self.weekly_reschedule_budget - self.weekly_reschedule_used)

    def reset_weekly_reschedule_budget(
        self,
        now: datetime,
        *,
        budget_week_start: date | None = None,
    ) -> None:
        """Reset weekly reschedule counter to 0 (e.g. after Weekly Review completion, FR-REPORT-002)."""
        self.weekly_reschedule_used = 0
        if budget_week_start is not None:
            self.budget_week_start = budget_week_start
        self.updated_at = now

    def weekly_reschedules_left_in(self, week_start: date) -> int:
        """Remaining overdue reschedules, treating a counter from an earlier week as reset."""
        if self.budget_week_start is None or self.budget_week_start < week_start:
            return self.weekly_reschedule_budget
        return self.weekly_reschedule_remaining

    def consume_weekly_reschedule(self, week_start: date, now: datetime) -> None:
        """Spend one weekly overdue reschedule (BUSR-06, FR-ADAPT-002)."""
        if self.weekly_reschedules_left_in(week_start) <= 0:
            raise RescheduleBudgetExhaustedError()
        if self.budget_week_start is None or self.budget_week_start < week_start:
            self.weekly_reschedule_used = 0
            self.budget_week_start = week_start
        self.weekly_reschedule_used += 1
        self.updated_at = now

    def complete_reset_ritual(self, now: datetime) -> None:
        """Clear the derived DORMANT flag after a restart plan is applied (FR-ADAPT-003)."""
        self.reset_ritual_count += 1
        self.last_study_activity_at = now
        self.updated_at = now

    @staticmethod
    def validate_active_limit(
        *,
        tier: str,
        current_active_count: int,
        max_active_roadmaps: int | None = None,
    ) -> None:
        max_allowed = (
            max_active_roadmaps
            if max_active_roadmaps is not None
            else get_max_active_roadmaps_for_tier(tier)
        )
        if current_active_count >= max_allowed:
            raise ActiveRoadmapLimitExceededError(
                tier=tier,
                current_active_count=current_active_count,
                max_allowed=max_allowed,
            )

    def activate(
        self,
        now: datetime,
        *,
        tier: str = "FREE",
        current_active_count: int = 0,
        max_active_roadmaps: int | None = None,
    ) -> None:
        """Transition INITIALIZED or PAUSED -> ACTIVE (with OS-02 active cap check)."""
        if self.status == RoadmapStatus.ACTIVE:
            self.updated_at = now
            return

        if self.status not in (RoadmapStatus.INITIALIZED, RoadmapStatus.PAUSED):
            raise InvalidRoadmapStateTransitionError(
                current_status=self.status.value,
                target_status=RoadmapStatus.ACTIVE.value,
            )

        self.validate_active_limit(
            tier=tier,
            current_active_count=current_active_count,
            max_active_roadmaps=max_active_roadmaps,
        )
        self.status = RoadmapStatus.ACTIVE
        self.updated_at = now

    def pause(self, now: datetime) -> None:
        """Transition ACTIVE -> PAUSED."""
        if self.status != RoadmapStatus.ACTIVE:
            raise InvalidRoadmapStateTransitionError(
                current_status=self.status.value,
                target_status=RoadmapStatus.PAUSED.value,
            )
        self.status = RoadmapStatus.PAUSED
        self.updated_at = now

    def complete(self, now: datetime) -> None:
        """Transition ACTIVE -> COMPLETED (immutable terminal state)."""
        if self.status != RoadmapStatus.ACTIVE:
            raise InvalidRoadmapStateTransitionError(
                current_status=self.status.value,
                target_status=RoadmapStatus.COMPLETED.value,
            )
        self.status = RoadmapStatus.COMPLETED
        self.updated_at = now

    def archive(self, now: datetime) -> None:
        """Transition INITIALIZED | ACTIVE | PAUSED -> ARCHIVED (immutable terminal state)."""
        if self.status in (RoadmapStatus.COMPLETED, RoadmapStatus.ARCHIVED):
            raise InvalidRoadmapStateTransitionError(
                current_status=self.status.value,
                target_status=RoadmapStatus.ARCHIVED.value,
            )
        self.status = RoadmapStatus.ARCHIVED
        self.updated_at = now


def _utc_microseconds(dt: datetime) -> int:
    aware = dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
    delta = aware - _UTC_EPOCH
    return (delta.days * 86_400 + delta.seconds) * 1_000_000 + delta.microseconds


def _edf_keep_priority_key(roadmap: Roadmap) -> tuple[bool, date, bool, int, int, str]:
    return (
        roadmap.target_date is None,
        roadmap.target_date if roadmap.target_date is not None else date.max,
        roadmap.last_study_activity_at is None,
        (
            -_utc_microseconds(roadmap.last_study_activity_at)
            if roadmap.last_study_activity_at is not None
            else 0
        ),
        -_utc_microseconds(roadmap.created_at),
        str(roadmap.id),
    )


def select_roadmaps_to_pause_for_edf(
    active_roadmaps: Sequence[Roadmap],
    *,
    max_active: int = FREE_MAX_ACTIVE_ROADMAPS,
) -> list[Roadmap]:
    """Select excess active roadmaps to pause under Earliest Deadline First (UC-ACC-10, BR-DOWN-01/02).

    Roadmaps kept ACTIVE are prioritized by:
    1. ``target_date`` ascending (explicit deadlines before deadline-less roadmaps),
    2. ``last_study_activity_at`` descending (most recently active kept; ``None`` sorts last),
    3. ``created_at`` descending, then ``str(id)`` ascending for deterministic tie-breaking.
    """
    keep_limit = max(0, int(max_active))
    if len(active_roadmaps) <= keep_limit:
        return []
    ranked = sorted(active_roadmaps, key=_edf_keep_priority_key)
    return ranked[keep_limit:]
