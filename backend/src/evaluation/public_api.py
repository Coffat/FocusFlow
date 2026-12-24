from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Literal, Protocol
from uuid import UUID

from src.shared_kernel.domain.events import DomainEvent
from src.shared_kernel.domain.study_preferences import StudyPreferences

__all__ = [
    "AIReviewGeneratedEvent",
    "DominoAvailabilityInputDTO",
    "DominoBlockInputDTO",
    "DominoDependencyInputDTO",
    "DominoOccupiedIntervalDTO",
    "DominoShiftEnginePort",
    "DominoShiftMode",
    "DominoShiftRequestDTO",
    "DominoShiftRequestedEvent",
    "DominoShiftResultDTO",
    "DominoSlotWindowDTO",
    "DominoSoftOverflowWarningDTO",
    "DominoTaskInputDTO",
    "DominoViolationDTO",
    "EvaluationMetricsDTO",
    "EvaluationMetricsQueryPort",
    "PauseRecordDTO",
    "PauseRecordPort",
    "ScheduleChangeLogEntryDTO",
    "ScheduleChangeLogPort",
    "ShiftedBlockPlanDTO",
    "ShiftedTaskPlanDTO",
    "DominoSlotPlacementDTO",
    "ProveRemediationContextDTO",
    "ProveRemediationQueryPort",
    "create_prove_remediation_port",
    "register_prove_remediation_factory",
    "DominoSlotSearchRequestDTO",
    "create_domino_shift_engine",
    "create_pause_record_port",
    "create_schedule_change_log_port",
    "register_domino_shift_engine_factory",
    "register_pause_record_factory",
    "register_schedule_change_log_factory",
]

DominoShiftMode = Literal["PAUSE", "EARLY_RESUME", "ON_TIME_RESUME", "LATE_RESUME"]


@dataclass(frozen=True, slots=True)
class DominoSlotWindowDTO:
    """Single Mode B availability slot window in learner local minutes from midnight."""

    start_minute: int
    end_minute: int
    end_day_offset: int = 0


@dataclass(frozen=True, slots=True)
class DominoAvailabilityInputDTO:
    """Learner availability constraints supplied to DominoShiftEngine."""

    mode: Literal["MODE_A", "MODE_B"] = "MODE_A"
    timezone: str = "Asia/Ho_Chi_Minh"
    default_daily_quota_minutes: int = 120
    daily_quota_minutes: dict[int, int] = field(default_factory=dict)
    daily_workload_cap_minutes: int | None = None
    disabled_weekdays: frozenset[int] = frozenset()
    slots_by_weekday: dict[int, tuple[DominoSlotWindowDTO, ...]] = field(default_factory=dict)
    allowed_window_start_minute: int | None = None
    allowed_window_end_minute: int | None = None
    preferences: StudyPreferences = StudyPreferences()


@dataclass(frozen=True, slots=True)
class DominoOccupiedIntervalDTO:
    """Occupied time or daily capacity from other active roadmaps or external calendars."""

    block_date: date
    start_minute: int | None
    end_minute: int | None
    duration_minutes: int
    source: str = "OTHER_ROADMAP"


@dataclass(frozen=True, slots=True)
class DominoTaskInputDTO:
    """Immutable task snapshot for DominoShiftEngine."""

    task_id: UUID
    title: str
    status: str
    scheduled_date: date | None
    scheduled_start: datetime | None
    scheduled_end: datetime | None
    estimated_minutes: int


@dataclass(frozen=True, slots=True)
class DominoBlockInputDTO:
    """Immutable schedule block snapshot for DominoShiftEngine."""

    block_id: UUID
    task_id: UUID
    sequence_in_task: int
    block_date: date
    start_time: datetime | None
    end_time: datetime | None
    scheduled_duration_minutes: int
    is_protected: bool
    status: str
    block_type: str = "STUDY"


@dataclass(frozen=True, slots=True)
class DominoDependencyInputDTO:
    """Directed prerequisite edge between two tasks (predecessor -> successor)."""

    predecessor_id: UUID
    successor_id: UUID
    is_mandatory: bool = True


@dataclass(frozen=True, slots=True)
class DominoShiftRequestDTO:
    """Complete deterministic input contract for DominoShiftEngine.compute_shift."""

    mode: DominoShiftMode
    pause_start_date: date
    pause_end_date: date
    current_local_date: date
    target_date: date | None
    tasks: tuple[DominoTaskInputDTO, ...]
    blocks: tuple[DominoBlockInputDTO, ...]
    dependencies: tuple[DominoDependencyInputDTO, ...]
    availability: DominoAvailabilityInputDTO
    occupied_intervals: tuple[DominoOccupiedIntervalDTO, ...] = ()
    horizon_days: int = 365
    # FR-PAUSE-002: no re-allocated unit may land on a day earlier than a unit that precedes it
    # in the original order. Disable only for experiments; production callers keep the default.
    preserve_original_order: bool = True
    # Learner-local minute of `current_local_date` at which a resume happens. Time already elapsed
    # today is then never offered. Ignored by PAUSE, which always places after the pause ends.
    current_local_minute: int | None = None


@dataclass(frozen=True, slots=True)
class ShiftedBlockPlanDTO:
    """Computed schedule placement for an eligible schedule block."""

    block_id: UUID
    task_id: UUID
    old_date: date
    new_date: date
    old_start: datetime | None
    new_start: datetime | None
    old_end: datetime | None
    new_end: datetime | None
    duration_minutes: int
    was_protected: bool
    changed: bool


@dataclass(frozen=True, slots=True)
class ShiftedTaskPlanDTO:
    """Computed schedule placement for an eligible task (blockless or block-aggregated)."""

    task_id: UUID
    old_date: date | None
    new_date: date
    old_start: datetime | None
    new_start: datetime | None
    old_end: datetime | None
    new_end: datetime | None
    duration_minutes: int
    changed: bool


@dataclass(frozen=True, slots=True)
class DominoSoftOverflowWarningDTO:
    """Soft Overflow warning (<= 30m on last slot of day in Mode B, BUSR-04)."""

    task_index: int
    task_id: UUID
    task_title: str
    scheduled_date: date
    overflow_minutes: int
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_index": self.task_index,
            "task_id": str(self.task_id),
            "task_title": self.task_title,
            "scheduled_date": self.scheduled_date.isoformat(),
            "overflow_minutes": self.overflow_minutes,
            "message": self.message,
        }


@dataclass(frozen=True, slots=True)
class DominoViolationDTO:
    """Hard constraint violation preventing a valid Domino Shift schedule."""

    rule_code: str
    field: str
    expected_bound: str
    actual_value: str
    suggested_fix: str
    task_index: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_index": self.task_index,
            "field": self.field,
            "rule_code": self.rule_code,
            "expected_bound": self.expected_bound,
            "actual_value": self.actual_value,
            "suggested_fix": self.suggested_fix,
        }


@dataclass(frozen=True, slots=True)
class DominoShiftResultDTO:
    """Deterministic output of DominoShiftEngine.compute_shift."""

    status: Literal["VALID", "SOFT_OVERFLOW", "INVALID"]
    shifted_blocks: tuple[ShiftedBlockPlanDTO, ...]
    shifted_tasks: tuple[ShiftedTaskPlanDTO, ...]
    soft_overflow_warnings: tuple[DominoSoftOverflowWarningDTO, ...]
    violations: tuple[DominoViolationDTO, ...]
    available_days_shifted: int
    total_shifted_minutes: int
    projected_end_date: date | None
    deadline_exceeded: bool
    protected_blocks_shifted: tuple[UUID, ...]
    # Actionable overrun metrics (0 when the projected end date respects target_date).
    deadline_overrun_days: int = 0
    remaining_minutes_after_target: int = 0


@dataclass(frozen=True, slots=True)
class DominoSlotSearchRequestDTO:
    """Find the earliest free, availability-compliant slot for ONE new unit of work
    (e.g. a remedial REVISION block). Uses the same placement rules as Domino Shift."""

    earliest_date: date
    duration_minutes: int
    availability: DominoAvailabilityInputDTO
    occupied_intervals: tuple[DominoOccupiedIntervalDTO, ...] = ()
    horizon_days: int = 14
    earliest_minute_on_first_day: int | None = None
    allow_soft_overflow: bool = False


@dataclass(frozen=True, slots=True)
class DominoSlotPlacementDTO:
    block_date: date
    start_time: datetime
    end_time: datetime
    overflow_minutes: int = 0


class DominoShiftEnginePort(Protocol):
    """Cross-context port exposing the pure deterministic DominoShiftEngine."""

    def compute_shift(self, request: DominoShiftRequestDTO) -> DominoShiftResultDTO: ...

    def find_earliest_slot(
        self, request: DominoSlotSearchRequestDTO
    ) -> DominoSlotPlacementDTO | None: ...


_domino_shift_engine_factory: Any = None


def register_domino_shift_engine_factory(factory: Any) -> None:
    global _domino_shift_engine_factory
    _domino_shift_engine_factory = factory


def create_domino_shift_engine() -> DominoShiftEnginePort:
    if _domino_shift_engine_factory is None:
        import importlib

        module = importlib.import_module("src.evaluation.domain.services.domino_shift_engine")
        engine_cls: Any = module.DominoShiftEngine
        engine: DominoShiftEnginePort = engine_cls()
        return engine
    res: DominoShiftEnginePort = _domino_shift_engine_factory()
    return res


@dataclass(frozen=True, kw_only=True)
class DominoShiftRequestedEvent(DomainEvent):
    """Published when DominoShiftEngine requests schedule adaptation for overdue tasks (UC-20)."""

    user_id: UUID
    roadmap_id: UUID
    shift_days: int


@dataclass(frozen=True, kw_only=True)
class AIReviewGeneratedEvent(DomainEvent):
    """Published when a weekly/milestone SRL AI Review completes (UC-19)."""

    user_id: UUID
    review_id: UUID


@dataclass(frozen=True)
class EvaluationMetricsDTO:
    """Read-only quantitative metrics DTO (Adherence Rate, Velocity, Streak)."""

    user_id: UUID
    adherence_rate: float
    streak_days: int


class EvaluationMetricsQueryPort(Protocol):
    """Cross-context read-only query port for Evaluation & Analytics."""

    async def get_latest_metrics(self, user_id: UUID) -> EvaluationMetricsDTO: ...


@dataclass(frozen=True, slots=True)
class ScheduleChangeLogEntryDTO:
    """Immutable DTO returned after recording a schedule change log entry."""

    id: UUID
    roadmap_id: UUID
    schedule_id: UUID | None
    task_id: UUID | None
    trigger_type: str
    reason: str | None
    affected_tasks_count: int
    total_shifted_minutes: int
    diff_payload: dict[str, Any] = field(default_factory=dict)
    created_at: datetime | None = None
    counts_toward_budget: bool = True
    disruption_category: str | None = None


class ScheduleChangeLogPort(Protocol):
    """Cross-context port exposed by Evaluation to Planning & Execution to log schedule changes."""

    async def log_schedule_change(
        self,
        *,
        roadmap_id: UUID,
        trigger_type: str = "AI_REPLAN",
        schedule_id: UUID | None = None,
        task_id: UUID | None = None,
        reason: str | None = None,
        affected_tasks_count: int = 1,
        total_shifted_minutes: int = 0,
        diff_payload: dict[str, Any] | None = None,
        now: datetime | None = None,
        counts_toward_budget: bool = True,
        disruption_category: str | None = None,
    ) -> ScheduleChangeLogEntryDTO: ...

    async def record_change_log(
        self,
        *,
        roadmap_id: UUID,
        trigger_type: str = "AI_REPLAN",
        schedule_id: UUID | None = None,
        task_id: UUID | None = None,
        reason: str | None = None,
        affected_tasks_count: int = 1,
        total_shifted_minutes: int = 0,
        diff_payload: dict[str, Any] | None = None,
        now: datetime | None = None,
        counts_toward_budget: bool = True,
        disruption_category: str | None = None,
    ) -> ScheduleChangeLogEntryDTO: ...


_schedule_change_log_factory: Any = None


def register_schedule_change_log_factory(factory: Any) -> None:
    global _schedule_change_log_factory
    _schedule_change_log_factory = factory


def create_schedule_change_log_port(session: Any) -> ScheduleChangeLogPort:
    if _schedule_change_log_factory is None:
        import importlib

        importlib.import_module("src.evaluation.infrastructure.adapters")
    res: ScheduleChangeLogPort = _schedule_change_log_factory(session)
    return res


@dataclass(frozen=True, slots=True)
class PauseRecordDTO:
    """Immutable DTO representing a persisted `pause_records` lifecycle row."""

    id: UUID
    roadmap_id: UUID
    pause_start_date: date
    pause_end_date: date
    shifted_days: int
    reason: str | None
    status: str
    created_at: datetime | None = None
    updated_at: datetime | None = None


class PauseRecordPort(Protocol):
    """Cross-context port exposed by Evaluation to Planning for atomic pause_records lifecycle."""

    async def get_active_pause(self, roadmap_id: UUID) -> PauseRecordDTO | None: ...

    async def list_active_pauses(self) -> list[PauseRecordDTO]: ...

    async def list_past_pauses(self, roadmap_ids: Sequence[UUID]) -> list[PauseRecordDTO]:
        """Finished pauses, so time off is not counted as inactivity."""
        ...

    async def create_active_pause(
        self,
        *,
        roadmap_id: UUID,
        pause_start_date: date,
        pause_end_date: date | None = None,
        reason: str | None = None,
        now: datetime | None = None,
    ) -> PauseRecordDTO: ...

    async def complete_active_pause(
        self,
        *,
        roadmap_id: UUID,
        actual_end_date: date,
        shifted_days: int | None = None,
        now: datetime | None = None,
    ) -> PauseRecordDTO | None: ...


_pause_record_factory: Any = None


def register_pause_record_factory(factory: Any) -> None:
    global _pause_record_factory
    _pause_record_factory = factory


def create_pause_record_port(session: Any) -> PauseRecordPort:
    if _pause_record_factory is None:
        import importlib

        importlib.import_module("src.evaluation.infrastructure.adapters")
    res: PauseRecordPort = _pause_record_factory(session)
    return res


# ---------------------------------------------------------------------------
# Prove Mode remediation context (UC-20) consumed by Planning to propose a REVISION block.
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ProveRemediationContextDTO:
    proof_id: UUID
    milestone_id: UUID
    user_id: UUID
    status: str
    score: int | None
    mistake_categories: tuple[str, ...] = ()
    weakest_concepts: tuple[str, ...] = ()
    focus_points: tuple[str, ...] = ()
    corrective_action: str | None = None


class ProveRemediationQueryPort(Protocol):
    async def get_remediation_context(
        self, *, user_id: UUID, proof_id: UUID
    ) -> ProveRemediationContextDTO | None:
        """Owner-scoped; returns None for foreign or unknown proofs (IDOR -> 404)."""
        ...


_prove_remediation_factory: object = None


def register_prove_remediation_factory(factory: object) -> None:
    global _prove_remediation_factory
    _prove_remediation_factory = factory


def create_prove_remediation_port(session: object) -> ProveRemediationQueryPort:
    global _prove_remediation_factory
    if _prove_remediation_factory is None:
        import importlib

        importlib.import_module("src.evaluation.infrastructure.adapters.prove_remediation_adapter")
    assert callable(_prove_remediation_factory)
    res: ProveRemediationQueryPort = _prove_remediation_factory(session)
    return res
