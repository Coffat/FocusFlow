from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Any, Literal, Protocol, runtime_checkable
from uuid import UUID

from src.shared_kernel.domain.events import DomainEvent
from src.shared_kernel.domain.exceptions import DomainError
from src.shared_kernel.domain.model_pricing import ModelPricingOverride
from src.shared_kernel.domain.study_preferences import StudyPreferences

__all__ = [
    "GOAL_SCOPED_MEMORY_KEY_BASES",
    "LearnerMemoryScope",
    "goal_scoped_memory_key",
    "is_goal_scoped_memory_key",
    "AICallSummarySnapshotDTO",
    "AIUsageQueryPort",
    "AccountDeletedEvent",
    "AvailabilityGateResultDTO",
    "AvailabilityQueryPort",
    "AvailabilitySnapshotDTO",
    "AvailabilityUpdatedEvent",
    "CalendarBusyIntervalDTO",
    "CalendarConnectionQueryPort",
    "CalendarConnectionSnapshotDTO",
    "CalendarSyncFacadePort",
    "ConceptMasterySnapshotDTO",
    "ExternalCalendarBusyBlockDTO",
    "InsufficientQuotaError",
    "LearnerMemoryItemSnapshotDTO",
    "LearnerMemoryQueryPort",
    "LearnerProfileDTO",
    "LearnerProfileQueryPort",
    "PaymentFailedEvent",
    "ProposedTaskBlockDTO",
    "QuotaExceededError",
    "QuotaExceededException",
    "QuotaExhaustedError",
    "QuotaFacadePort",
    "QuotaReservationNotFoundError",
    "UserDowngradedToFreeEvent",
    "UserQueryPort",
    "UserSnapshotDTO",
    "UserUpgradedToPremiumEvent",
    "WeeklyAvailabilityQueryPort",
    "WeeklyAvailabilitySnapshotDTO",
    "WeeklyAvailabilityWindowDTO",
    "create_ai_usage_query_port",
    "create_availability_query_port",
    "create_calendar_connection_query_port",
    "create_calendar_sync_facade",
    "create_learner_memory_query_port",
    "create_learner_profile_query_port",
    "create_quota_facade",
    "create_user_query_port",
    "create_weekly_availability_query_port",
    "get_weekly_availability_snapshot",
    "register_account_port_factories",
]


@dataclass(frozen=True, kw_only=True)
class AvailabilityUpdatedEvent(DomainEvent):
    """Published when a learner updates their Mode A/B availability profile (UC-03)."""

    user_id: UUID
    availability_mode: str
    aggregate_type: str = "AvailabilityProfile"


@dataclass(frozen=True, kw_only=True)
class UserUpgradedToPremiumEvent(DomainEvent):
    """Published when a learner completes a Premium subscription payment (UC-05)."""

    user_id: UUID
    plan_tier: str = "PRO"
    plan_code: str = "PREMIUM_MONTHLY"
    premium_expires_at: datetime | None = None
    transaction_id: UUID | None = None
    aggregate_type: str = "User"


@dataclass(frozen=True, kw_only=True)
class PaymentFailedEvent(DomainEvent):
    """Published when a PENDING payment transaction transitions to FAILED, CANCELLED, or EXPIRED."""

    user_id: UUID
    transaction_id: UUID
    transaction_ref: str
    plan_code: str = "PREMIUM_MONTHLY"
    amount_vnd: int = 0
    status: Literal["FAILED", "CANCELLED", "EXPIRED"] = "FAILED"
    failure_reason: str | None = None
    aggregate_type: str = "PaymentTransaction"


@dataclass(frozen=True, kw_only=True)
class UserDowngradedToFreeEvent(DomainEvent):
    """Published when an expired Premium subscription is downgraded to FREE (UC-ACC-10)."""

    user_id: UUID
    expired_at: datetime
    max_active_roadmaps: int = 3
    aggregate_type: str = "User"


@dataclass(frozen=True, kw_only=True)
class AccountDeletedEvent(DomainEvent):
    """Published when a learner permanently deletes their account (FR-PROFILE-002, GDPR)."""

    user_id: UUID
    aggregate_type: str = "User"


class QuotaExceededError(DomainError):
    """Raised when a user does not have sufficient AI credits/quota for an operation (BUSR-10)."""

    def __init__(
        self,
        message: str = "Hạn ngạch AI của bạn không đủ để thực hiện thao tác này.",
        code: str = "QUOTA_EXHAUSTED",
    ) -> None:
        super().__init__(message=message, code=code)


class QuotaReservationNotFoundError(DomainError):
    """Raised when an AI quota reservation cannot be found."""

    def __init__(
        self,
        message: str = "Không tìm thấy bản ghi giữ chỗ hạn ngạch AI.",
        code: str = "QUOTA_RESERVATION_NOT_FOUND",
    ) -> None:
        super().__init__(message=message, code=code)


QuotaExceededException = QuotaExceededError
QuotaExhaustedError = QuotaExceededError
InsufficientQuotaError = QuotaExceededError


@dataclass(frozen=True)
class AvailabilitySnapshotDTO:
    """Read-only DTO exposed to Planning & Evaluation contexts."""

    user_id: UUID
    mode: str
    daily_cap_minutes: int
    weekly_capacity_minutes: int
    updated_at: str | None = None
    daily_quota_minutes: dict[str, int] = field(default_factory=dict)
    availability_slots: tuple[dict[str, Any], ...] = ()
    disabled_weekdays: tuple[str, ...] = ()
    calendar_integration_mode: str = "NONE"
    allowed_window_start: str = "07:00"
    allowed_window_end: str = "23:00"
    min_session_minutes: int = 30
    is_persisted: bool = True
    preferences: StudyPreferences = StudyPreferences()


@dataclass(frozen=True)
class ProposedTaskBlockDTO:
    """Task block proposal submitted by Planning to be validated against learner availability."""

    task_id: UUID | None
    title: str
    day_of_week: str  # "monday" .. "sunday"
    start_time: str  # "HH:MM"
    end_time: str  # "HH:MM"
    end_day_offset: int = 0
    duration_minutes: int = 30


@dataclass(frozen=True)
class AvailabilityGateResultDTO:
    """Result of Tier-2 availability gate validation returned to Planning."""

    is_valid: bool
    has_soft_overflow: bool
    overflow_minutes: int
    violation_reasons: tuple[str, ...]
    availability_updated_at: str | None = None


class AvailabilityQueryPort(Protocol):
    """Cross-context read-only query & validation port exposed to Planning & Evaluation."""

    async def get_active_availability(self, user_id: UUID) -> AvailabilitySnapshotDTO | None: ...

    async def validate_schedule_proposal(
        self,
        user_id: UUID,
        proposed_tasks: list[ProposedTaskBlockDTO],
        occupied_tasks: list[ProposedTaskBlockDTO] | None = None,
        expected_updated_at: str | None = None,
    ) -> AvailabilityGateResultDTO: ...


class QuotaFacadePort(Protocol):
    """Cross-context port for 2-Phase ACID AI Quota Reservation (ADR-005 / BUSR-10)."""

    async def check_quota_available(
        self,
        user_id: UUID,
        min_credits: int = 1,
    ) -> bool: ...

    async def reserve_quota(
        self,
        user_id: UUID,
        operation_type: str = "ROADMAP_GEN",
        cost: int = 1,
        ttl_seconds: int = 120,
    ) -> UUID: ...

    async def commit_reservation(
        self,
        reservation_id: UUID,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        model_name: str = "gemini-3.8-flash",
    ) -> None: ...

    async def release_reservation(
        self,
        reservation_id: UUID,
        reason: str = "RELEASED",
    ) -> None: ...

    async def extend_reservation_ttl(
        self,
        reservation_id: UUID,
        *,
        ttl_seconds: int = 120,
    ) -> bool: ...

    async def expire_stale_reservations(self, now: datetime | None = None) -> int: ...

    async def record_attempt_usage(
        self,
        *,
        user_id: UUID,
        action_type: str,
        requested_model: str = "gemini-3.8-flash",
        resolved_model: str | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        thinking_tokens: int = 0,
        latency_ms: int = 0,
        status: Literal["SUCCESS", "FAILED", "RATE_LIMITED", "TIMEOUT"] = "SUCCESS",
        usage_completeness: Literal["COMPLETE", "PARTIAL", "UNKNOWN"] = "COMPLETE",
        usage_source: Literal[
            "GATEWAY_TELEMETRY", "CACHE", "ESTIMATED", "UNKNOWN"
        ] = "GATEWAY_TELEMETRY",
        error_code: str | None = None,
        error_message: str | None = None,
        attempt_no: int = 1,
        idempotency_key: str | None = None,
        reservation_id: UUID | None = None,
        pricing_override: ModelPricingOverride | None = None,
    ) -> Any: ...


@dataclass(frozen=True)
class LearnerProfileDTO:
    """Read-only Learner Profile DTO exposed to Planning & Evaluation contexts (ADR-010)."""

    user_id: UUID
    opt_session_minutes: int = 25
    estimation_bias_beta: float = 1.0
    peak_productivity_slots: dict[str, Any] = field(default_factory=dict)
    is_cold_start: bool = True

    @property
    def optimal_focus_duration_mins(self) -> int:
        return self.opt_session_minutes

    @property
    def estimation_bias_factor(self) -> float:
        return self.estimation_bias_beta


class LearnerProfileQueryPort(Protocol):
    """Cross-context read-only query port for Zimmerman SRL Learner Profile (UC-07/08, ADR-010)."""

    async def get_learner_profile(self, user_id: UUID) -> LearnerProfileDTO: ...


@dataclass(frozen=True, slots=True)
class LearnerMemoryItemSnapshotDTO:
    """Read-only Learner Memory Item snapshot exposed across bounded contexts."""

    id: UUID
    user_id: UUID
    category: str
    memory_key: str
    memory_value: str
    confidence: float
    source_workflow: str
    status: str = "CONFIRMED"


@dataclass(frozen=True, slots=True)
class ConceptMasterySnapshotDTO:
    """Read-only Concept Mastery snapshot exposed across bounded contexts."""

    user_id: UUID
    concept_id: str
    mastery_score: float
    status: str
    evidence_count: int
    concept_name: str = ""
    last_evidence_type: str = ""
    mastery_level: str = "NOVICE"
    next_review_at: datetime | None = None
    review_interval_days: int = 0
    mistake_pattern_summary: dict[str, int] = field(default_factory=dict)


# Published key contract for goal-scoped learner memory (parsed by the account domain).
GOAL_SCOPED_MEMORY_KEY_BASES: tuple[str, ...] = (
    "preference:learning_style",
    "background:prior_knowledge",
    "background:practical_experience",
    "preference:desired_depth",
)


def goal_scoped_memory_key(base_key: str, goal_id: UUID) -> str:
    """Key for a learner fact that only holds for one goal's learning domain."""
    return f"{base_key}:goal:{goal_id}"


def is_goal_scoped_memory_key(memory_key: str) -> bool:
    return memory_key.startswith(GOAL_SCOPED_MEMORY_KEY_BASES)


@dataclass(frozen=True, slots=True)
class LearnerMemoryScope:
    """Restrict learner memory reads to one goal (plus global learner traits).

    Goal-scoped facts of other goals and execution evidence of other roadmaps/milestones are
    excluded so one learning domain never leaks into another goal's AI context.
    """

    goal_id: UUID
    roadmap_ids: frozenset[UUID] = frozenset()
    milestone_ids: frozenset[UUID] = frozenset()


class LearnerMemoryQueryPort(Protocol):
    """Cross-context port for reading & recording SRL Learner Memory & Concept Mastery."""

    async def list_active_memory_items(
        self,
        user_id: UUID,
        limit: int = 20,
        *,
        scope: LearnerMemoryScope | None = None,
    ) -> list[LearnerMemoryItemSnapshotDTO]: ...

    async def list_concept_masteries(
        self,
        user_id: UUID,
        concept_ids: list[str] | None = None,
    ) -> list[ConceptMasterySnapshotDTO]: ...

    async def list_due_concept_reviews(
        self,
        user_id: UUID,
        *,
        now: datetime,
        limit: int = 20,
    ) -> list[ConceptMasterySnapshotDTO]:
        """Concepts whose spaced-repetition review is due (`next_review_at <= now`), most overdue first."""
        ...

    async def list_system_concept_masteries(
        self,
        *,
        user_id: UUID | None = None,
        since: datetime | None = None,
    ) -> list[ConceptMasterySnapshotDTO]: ...

    async def upsert_memory_and_mastery_feedback(
        self,
        user_id: UUID,
        *,
        memories: list[dict[str, Any]] | None = None,
        masteries: list[dict[str, Any]] | None = None,
    ) -> None: ...


@dataclass(frozen=True)
class UserSnapshotDTO:
    """Read-only user profile DTO exposed across bounded contexts."""

    id: UUID
    email: str
    full_name: str
    role: str
    tier: str
    is_locked: bool
    timezone: str = "Asia/Ho_Chi_Minh"
    max_active_roadmaps: int | None = None
    learner_memory_enabled: bool = True
    analytics_consent_enabled: bool = False
    processing_restricted: bool = False
    age_verified_16_plus: bool = False
    privacy_policy_version: str | None = None
    deleted_at: datetime | None = None


class UserQueryPort(Protocol):
    """Cross-context read-only query port for User information."""

    async def get_user_by_id(self, user_id: UUID) -> UserSnapshotDTO | None: ...

    async def get_user_by_email(self, email: str) -> UserSnapshotDTO | None: ...

    async def get_users_by_ids(self, user_ids: Sequence[UUID]) -> dict[UUID, UserSnapshotDTO]: ...


@dataclass(frozen=True)
class CalendarConnectionSnapshotDTO:
    """Read-only external calendar connection DTO exposed to Planning context (UC-17)."""

    user_id: UUID
    provider: str
    sync_status: str
    external_calendar_id: str
    source_calendars: tuple[str, ...]
    last_synced_at: str | None = None
    is_active: bool = True


@dataclass(frozen=True)
class CalendarBusyIntervalDTO:
    """External calendar busy interval passed to Planning for conflict-free scheduling."""

    start_time: datetime
    end_time: datetime


@runtime_checkable
class CalendarConnectionQueryPort(Protocol):
    """Cross-context read-only query port for Google/Outlook Calendar connection state."""

    async def get_connection_snapshot(
        self,
        user_id: UUID,
        provider: str = "GOOGLE",
    ) -> CalendarConnectionSnapshotDTO | None: ...

    async def get_free_busy_intervals(
        self,
        user_id: UUID,
        time_min: datetime,
        time_max: datetime,
        provider: str = "GOOGLE",
    ) -> list[CalendarBusyIntervalDTO]: ...


@runtime_checkable
class CalendarSyncFacadePort(Protocol):
    """Cross-context facade port for calendar synchronization operations (UC-17)."""

    async def sync_schedule_blocks_to_google(
        self,
        schedule_id: UUID,
        user_id: UUID,
    ) -> str: ...


@dataclass(frozen=True, slots=True)
class WeeklyAvailabilityWindowDTO:
    """Single weekly availability window (Mode A allowed window or Mode B fixed slot)."""

    day_of_week: int  # 0=Monday .. 6=Sunday
    day_name: str  # "monday" .. "sunday"
    start_time: time
    end_time: time
    energy_level: str = "MEDIUM"  # "HIGH" | "MEDIUM" | "LOW"
    end_day_offset: int = 0
    slot_type: str = "ALLOWED"  # "ALLOWED" | "FIXED"


@dataclass(frozen=True, slots=True)
class ExternalCalendarBusyBlockDTO:
    """External calendar busy block within the requested week."""

    start_at: datetime
    end_at: datetime
    summary: str = "Lịch bận"
    source: str = "GOOGLE_CALENDAR"


@dataclass(frozen=True, slots=True)
class WeeklyAvailabilitySnapshotDTO:
    """Read-only weekly availability windows & external busy blocks snapshot for Execution."""

    user_id: UUID
    week_start: date
    week_end: date
    availability_mode: Literal["MODE_A", "MODE_B"] | None
    daily_capacity_minutes: int | None
    daily_capacity_by_day: dict[str, int] = field(default_factory=dict)
    windows: tuple[WeeklyAvailabilityWindowDTO, ...] = ()
    external_busy_blocks: tuple[ExternalCalendarBusyBlockDTO, ...] = ()
    timezone: str = "Asia/Ho_Chi_Minh"


@runtime_checkable
class WeeklyAvailabilityQueryPort(Protocol):
    """Cross-context read-only query port for weekly availability windows & external busy blocks."""

    async def get_weekly_availability_snapshot(
        self,
        user_id: UUID,
        week_start: date,
        week_end: date,
    ) -> WeeklyAvailabilitySnapshotDTO: ...


@dataclass(frozen=True, slots=True)
class AICallSummarySnapshotDTO:
    """Read-only AI usage & cost summary snapshot exposed across bounded contexts."""

    total_calls: int = 0
    success_calls: int = 0
    failed_calls: int = 0
    timeout_calls: int = 0
    rate_limited_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    estimated_cost_usd: float = 0.0
    unpriced_calls: int = 0
    incomplete_cost_calls: int = 0
    cost_completeness_status: Literal["COMPLETE", "INCOMPLETE_LOWER_BOUND"] = "COMPLETE"


class AIUsageQueryPort(Protocol):
    """Cross-context read-only query port for `ai_usage_logs` aggregates (UC-28)."""

    async def get_ai_call_summary(
        self,
        *,
        user_id: UUID | None = None,
        roadmap_id: UUID | None = None,
        since: datetime | None = None,
    ) -> AICallSummarySnapshotDTO: ...


_quota_factory: Any = None
_availability_factory: Any = None
_learner_profile_factory: Any = None
_user_query_factory: Any = None
_calendar_connection_query_factory: Any = None
_calendar_sync_facade_factory: Any = None
_weekly_availability_factory: Any = None
_ai_usage_query_factory: Any = None
_autonomous_quota_factory: Any = None


def register_account_port_factories(
    *,
    quota_factory: Any = None,
    availability_factory: Any = None,
    learner_profile_factory: Any = None,
    user_query_factory: Any = None,
    calendar_connection_query_factory: Any = None,
    calendar_sync_facade_factory: Any = None,
    weekly_availability_factory: Any = None,
    ai_usage_query_factory: Any = None,
    autonomous_quota_factory: Any = None,
) -> None:
    global \
        _quota_factory, \
        _availability_factory, \
        _learner_profile_factory, \
        _user_query_factory, \
        _calendar_connection_query_factory, \
        _calendar_sync_facade_factory, \
        _weekly_availability_factory, \
        _ai_usage_query_factory, \
        _autonomous_quota_factory
    if quota_factory is not None:
        _quota_factory = quota_factory
    if availability_factory is not None:
        _availability_factory = availability_factory
    if learner_profile_factory is not None:
        _learner_profile_factory = learner_profile_factory
    if user_query_factory is not None:
        _user_query_factory = user_query_factory
    if calendar_connection_query_factory is not None:
        _calendar_connection_query_factory = calendar_connection_query_factory
    if calendar_sync_facade_factory is not None:
        _calendar_sync_facade_factory = calendar_sync_facade_factory
    if weekly_availability_factory is not None:
        _weekly_availability_factory = weekly_availability_factory
    if ai_usage_query_factory is not None:
        _ai_usage_query_factory = ai_usage_query_factory
    if autonomous_quota_factory is not None:
        _autonomous_quota_factory = autonomous_quota_factory


def _ensure_account_factories_loaded() -> None:
    if _quota_factory is None:
        import importlib

        importlib.import_module("src.account.infrastructure.adapters")


def create_ai_usage_query_port(session: Any) -> AIUsageQueryPort:
    _ensure_account_factories_loaded()
    assert callable(_ai_usage_query_factory)
    res: AIUsageQueryPort = _ai_usage_query_factory(session)
    return res


def create_quota_facade(session: Any) -> QuotaFacadePort:
    _ensure_account_factories_loaded()
    res: QuotaFacadePort = _quota_factory(session)
    return res


def create_autonomous_quota_facade(session_factory: Any = None) -> QuotaFacadePort:
    """Quota facade whose every step commits on its own, for LLM calls outside a transaction."""
    _ensure_account_factories_loaded()
    res: QuotaFacadePort = _autonomous_quota_factory(session_factory)
    return res


def create_availability_query_port(session: Any) -> AvailabilityQueryPort:
    _ensure_account_factories_loaded()
    res: AvailabilityQueryPort = _availability_factory(session)
    return res


def create_learner_profile_query_port(session: Any) -> LearnerProfileQueryPort:
    _ensure_account_factories_loaded()
    res: LearnerProfileQueryPort = _learner_profile_factory(session)
    return res


def create_learner_memory_query_port(session: Any) -> LearnerMemoryQueryPort:
    _ensure_account_factories_loaded()
    res: LearnerMemoryQueryPort = _learner_profile_factory(session)
    return res


def create_user_query_port(session: Any) -> UserQueryPort:
    _ensure_account_factories_loaded()
    res: UserQueryPort = _user_query_factory(session)
    return res


def create_calendar_connection_query_port(
    session: Any,
    calendar_provider: Any = None,
) -> CalendarConnectionQueryPort:
    _ensure_account_factories_loaded()
    res: CalendarConnectionQueryPort = _calendar_connection_query_factory(
        session, calendar_provider=calendar_provider
    )
    return res


def create_calendar_sync_facade(session: Any) -> CalendarSyncFacadePort:
    _ensure_account_factories_loaded()
    if _calendar_sync_facade_factory is None:
        import importlib

        importlib.import_module("src.account.infrastructure.adapters.calendar_sync_facade_adapter")
    assert callable(_calendar_sync_facade_factory)
    res: CalendarSyncFacadePort = _calendar_sync_facade_factory(session)
    return res


def create_weekly_availability_query_port(
    session: Any,
    calendar_provider: Any = None,
) -> WeeklyAvailabilityQueryPort:
    _ensure_account_factories_loaded()
    assert callable(_weekly_availability_factory)
    res: WeeklyAvailabilityQueryPort = _weekly_availability_factory(
        session, calendar_provider=calendar_provider
    )
    return res


async def get_weekly_availability_snapshot(
    session: Any,
    user_id: UUID,
    week_start: date,
    week_end: date,
    *,
    calendar_provider: Any = None,
) -> WeeklyAvailabilitySnapshotDTO:
    """Return weekly availability windows and external calendar busy blocks for Execution."""
    port = create_weekly_availability_query_port(session, calendar_provider=calendar_provider)
    return await port.get_weekly_availability_snapshot(
        user_id=user_id,
        week_start=week_start,
        week_end=week_end,
    )
