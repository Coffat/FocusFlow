from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Final, Protocol
from uuid import UUID

from src.shared_kernel.domain.events import DomainEvent

WEEKLY_REVIEW_COMPLETED_EVENT_TYPE: Final[str] = "WeeklyReviewCompleted"
# Consumer-side contract: evaluation emits it when a Prove Mode attempt is graded (UC-20).
MILESTONE_PROOF_GRADED_EVENT_TYPE: Final[str] = "MilestoneProofGraded"
# Emitted when an attempt is created and still awaits grading.
MILESTONE_PROOF_OPENED_EVENT_TYPE: Final[str] = "MilestoneProofOpened"


@dataclass(frozen=True, slots=True)
class WeeklyReviewCompletedPayloadDTO:
    """Outbox payload contract consumed by Planning on `WeeklyReviewCompleted` (FR-REPORT-002)."""

    user_id: UUID
    roadmap_id: UUID | None = None


@dataclass(frozen=True, kw_only=True)
class OfficialScheduleAppliedEvent(DomainEvent):
    """Published when a learner applies a verified ScheduleProposal as OfficialSchedule (UC-08)."""

    user_id: UUID
    roadmap_id: UUID
    schedule_id: UUID


@dataclass(frozen=True, kw_only=True)
class RoadmapPausedEvent(DomainEvent):
    """Published when an active roadmap is paused by the learner (UC-09)."""

    user_id: UUID
    roadmap_id: UUID


@dataclass(frozen=True, kw_only=True)
class TaskStalledThresholdReachedEvent(DomainEvent):
    """Published when a task exceeds the overdue/split threshold (UC-17)."""

    user_id: UUID
    task_id: UUID


@dataclass(frozen=True)
class TaskSummaryDTO:
    """Read-only DTO for Execution and Evaluation contexts."""

    task_id: UUID
    roadmap_id: UUID
    title: str
    estimated_pomodoros: int
    status: str


class RoadmapTaskQueryPort(Protocol):
    """Cross-context read-only query port for Tasks, Milestones, and OfficialSchedule."""

    async def get_task_summary(self, task_id: UUID) -> TaskSummaryDTO | None: ...


@dataclass(frozen=True, slots=True)
class MilestoneOwnershipDTO:
    milestone_id: UUID
    roadmap_id: UUID
    user_id: UUID
    title: str
    description: str | None = None
    learning_outcomes: tuple[str, ...] = ()
    completion_criteria: str | None = None
    required_concepts: tuple[str, ...] = ()
    unverified_concepts: tuple[str, ...] = ()
    task_titles: tuple[str, ...] = ()


class MilestoneOwnershipQueryPort(Protocol):
    async def get_milestone(self, milestone_id: UUID) -> MilestoneOwnershipDTO | None: ...

    async def roadmap_belongs_to(self, roadmap_id: UUID, user_id: UUID) -> bool: ...


_milestone_ownership_factory: Any = None


def register_milestone_ownership_factory(factory: Any) -> None:
    global _milestone_ownership_factory
    _milestone_ownership_factory = factory


def create_milestone_ownership_port(session: Any) -> MilestoneOwnershipQueryPort:
    global _milestone_ownership_factory
    if _milestone_ownership_factory is None:
        import importlib

        importlib.import_module("src.planning.infrastructure.adapters.milestone_ownership_adapter")
    assert callable(_milestone_ownership_factory)
    result: MilestoneOwnershipQueryPort = _milestone_ownership_factory(session)
    return result


@dataclass(frozen=True)
class ScheduleBlockSyncDTO:
    """Read-only ScheduleBlock DTO exposed for Calendar Sync (UC-17)."""

    id: UUID
    roadmap_id: UUID
    official_schedule_id: UUID
    task_id: UUID | None
    sequence_in_task: int
    block_type: str
    block_date: date
    start_time: datetime
    end_time: datetime
    scheduled_duration_minutes: int
    is_protected: bool
    status: str
    external_calendar_event_id: str | None
    etag: str | None
    sync_status: str
    last_synced_at: datetime | None
    placement_rationale: str | None


class ScheduleBlockSyncPort(Protocol):
    """Cross-context port exposed by Planning for Calendar Two-Way Sync (UC-17)."""

    async def get_blocks_for_schedule(
        self,
        official_schedule_id: UUID,
        sync_status_in: Sequence[str] | None = None,
    ) -> list[ScheduleBlockSyncDTO]: ...

    async def get_block_by_id(self, block_id: UUID) -> ScheduleBlockSyncDTO | None: ...

    async def get_block_by_external_event_id(
        self, external_event_id: str
    ) -> ScheduleBlockSyncDTO | None: ...

    async def update_block_sync_info(
        self,
        block_id: UUID,
        *,
        external_calendar_event_id: str | None = None,
        etag: str | None = None,
        sync_status: str | None = None,
        last_synced_at: datetime | None = None,
    ) -> None: ...


_schedule_block_sync_factory: Any = None


def register_schedule_block_sync_factory(factory: Any) -> None:
    global _schedule_block_sync_factory
    _schedule_block_sync_factory = factory


def create_schedule_block_sync_port(session: Any) -> ScheduleBlockSyncPort:
    global _schedule_block_sync_factory
    if _schedule_block_sync_factory is None:
        import importlib

        importlib.import_module("src.planning.infrastructure.adapters.schedule_block_sync_adapter")
    assert callable(_schedule_block_sync_factory)
    res: ScheduleBlockSyncPort = _schedule_block_sync_factory(session)
    return res


@dataclass(frozen=True, slots=True)
class PlanningActiveRoadmapDTO:
    id: UUID
    code: str
    title: str
    commitment_hours_per_week: float
    deadline: str | None
    completed_tasks: int
    total_tasks: int
    progress_pct: float
    next_task_code: str | None
    next_task_title: str | None
    weekly_reschedule_budget: int = 3
    weekly_reschedule_used: int = 0
    weekly_reschedule_remaining: int = 3


@dataclass(frozen=True, slots=True)
class PlanningDashboardScheduleBlockDTO:
    id: UUID
    day_of_week: int
    day_label: str
    start_time: str
    end_time: str
    title: str
    category: str
    status: str
    pomodoro_count: int
    duration_minutes: int
    roadmap_code: str
    description: str | None = None
    learning_resources: tuple[dict[str, Any], ...] = ()


class PlanningDashboardQueryPort(Protocol):
    async def get_active_roadmaps_for_user(
        self, user_id: UUID
    ) -> list[PlanningActiveRoadmapDTO]: ...

    async def get_week_schedule_blocks(
        self,
        user_id: UUID,
        start_date: date,
        end_date: date,
        user_timezone: str | None = None,
    ) -> list[PlanningDashboardScheduleBlockDTO]: ...

    async def get_monthly_target_hours(self, user_id: UUID) -> float: ...


_planning_dashboard_factory: Any = None


def register_planning_dashboard_factory(factory: Any) -> None:
    global _planning_dashboard_factory
    _planning_dashboard_factory = factory


def create_planning_dashboard_query_port(session: Any) -> PlanningDashboardQueryPort:
    global _planning_dashboard_factory
    if _planning_dashboard_factory is None:
        import importlib

        importlib.import_module("src.planning.infrastructure.adapters.planning_dashboard_adapter")
    assert callable(_planning_dashboard_factory)
    res: PlanningDashboardQueryPort = _planning_dashboard_factory(session)
    return res


@dataclass(frozen=True, slots=True)
class RoadmapExecutionContextDTO:
    """Read-only roadmap metadata exposed to Execution context."""

    roadmap_id: UUID
    user_id: UUID
    title: str
    status: str
    target_date: date | None
    official_schedule_id: UUID | None
    weekly_reschedule_budget: int
    weekly_reschedule_used: int
    budget_week_start: date | None

    @property
    def weekly_reschedule_remaining(self) -> int:
        return max(0, self.weekly_reschedule_budget - self.weekly_reschedule_used)


@dataclass(frozen=True, slots=True)
class MilestoneExecutionContextDTO:
    """Read-only milestone context exposed to Execution tasks."""

    milestone_id: UUID
    roadmap_id: UUID
    sequence_order: int
    title: str
    learning_outcomes: tuple[str, ...] = ()
    completion_criteria: str | None = None
    required_concepts: tuple[str, ...] = ()
    unverified_concepts: tuple[str, ...] = ()
    proof_status: str = "UNVERIFIED"

    @property
    def concept_keys(self) -> tuple[str, ...]:
        """All mastery keys evidence for this milestone can be recorded under."""
        keys = dict.fromkeys(
            [f"milestone:{self.milestone_id}", *self.required_concepts, *self.unverified_concepts]
        )
        return tuple(k for k in keys if k)


@dataclass(frozen=True, slots=True)
class ExecutionWeekScheduleBlockDTO:
    """ScheduleBlock + roadmap metadata exposed to Execution weekly schedule view."""

    id: UUID
    roadmap_id: UUID
    roadmap_title: str
    roadmap_status: str
    official_schedule_id: UUID
    task_id: UUID | None
    sequence_in_task: int
    block_type: str
    block_date: date
    start_time: datetime
    end_time: datetime
    scheduled_duration_minutes: int
    is_protected: bool
    status: str
    sync_status: str
    placement_rationale: str | None = None


@dataclass(frozen=True, slots=True)
class ManualSlotValidationResultDTO:
    """Result of deterministic Tier 2 validation for a manual task create/reschedule."""

    is_valid: bool
    violations: tuple[dict[str, Any], ...] = ()
    soft_overflow_warnings: tuple[dict[str, Any], ...] = ()
    calendar_conflicts: tuple[dict[str, Any], ...] = ()
    official_schedule_id: UUID | None = None
    availability_mode: str = "MODE_A"


class PlanningExecutionBridgePort(Protocol):
    """Cross-context bridge port exposed by Planning to Execution."""

    async def get_user_roadmaps_context(
        self,
        user_id: UUID,
        roadmap_id: UUID | None = None,
    ) -> list[RoadmapExecutionContextDTO]: ...

    async def get_roadmaps_context_by_ids(
        self,
        roadmap_ids: Sequence[UUID],
    ) -> dict[UUID, RoadmapExecutionContextDTO]: ...

    async def reset_weekly_reschedule_budgets(
        self,
        roadmap_ids: Sequence[UUID],
        current_monday: date,
        now: datetime,
    ) -> int: ...

    async def get_milestone_sequences(
        self,
        roadmap_ids: Sequence[UUID],
    ) -> dict[UUID, int]: ...

    async def get_milestones_context(
        self,
        roadmap_ids: Sequence[UUID],
    ) -> dict[UUID, MilestoneExecutionContextDTO]: ...

    async def verify_milestone_in_roadmap(
        self,
        user_id: UUID,
        roadmap_id: UUID,
        milestone_id: UUID,
    ) -> bool: ...

    async def get_week_schedule_blocks(
        self,
        user_id: UUID,
        start_date: date,
        end_date: date,
    ) -> list[ExecutionWeekScheduleBlockDTO]: ...

    async def verify_roadmap_writable(
        self,
        user_id: UUID,
        roadmap_id: UUID,
    ) -> date | None: ...

    async def validate_manual_task_slot(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID,
        task_id: UUID | None,
        scheduled_date: date,
        scheduled_start: datetime | None,
        scheduled_end: datetime | None,
        estimated_minutes: int,
        confirm_soft_overflow: bool = False,
    ) -> ManualSlotValidationResultDTO: ...

    async def sync_task_lifecycle_to_blocks(
        self,
        *,
        task_id: UUID,
        roadmap_id: UUID,
        new_status: str,
        scheduled_date: date | None,
        scheduled_start: datetime | None,
        scheduled_end: datetime | None,
        estimated_minutes: int,
        now: datetime,
    ) -> None: ...

    async def deduct_overdue_reschedule_budget(
        self,
        roadmap_id: UUID,
        now: datetime,
    ) -> int: ...

    async def record_study_activity_and_check_completion(
        self,
        roadmap_id: UUID,
        activity_at: datetime,
        all_tasks_completed: bool,
        now: datetime,
    ) -> str: ...


_planning_execution_bridge_factory: Any = None


def register_planning_execution_bridge_factory(factory: Any) -> None:
    global _planning_execution_bridge_factory
    _planning_execution_bridge_factory = factory


def create_planning_execution_bridge(session: Any) -> PlanningExecutionBridgePort:
    global _planning_execution_bridge_factory
    if _planning_execution_bridge_factory is None:
        import importlib

        importlib.import_module("src.planning.infrastructure.adapters.planning_execution_bridge")
    assert callable(_planning_execution_bridge_factory)
    res: PlanningExecutionBridgePort = _planning_execution_bridge_factory(session)
    return res


@dataclass(frozen=True, slots=True)
class ActiveRoadmapTargetDTO:
    """Read-only target for scheduled cross-context sweeps over ACTIVE roadmaps."""

    roadmap_id: UUID
    user_id: UUID


class PlanningReadQueryPort(Protocol):
    """Minimal read-only query port for cross-context Planning lookups."""

    async def filter_existing_concept_ids(
        self,
        concept_ids: Sequence[str],
    ) -> set[str]: ...

    async def get_latest_applied_proposal_data(
        self,
        roadmap_id: UUID,
        *,
        limit: int = 3,
    ) -> list[dict[str, Any]]: ...

    async def list_active_roadmap_targets(self) -> list[ActiveRoadmapTargetDTO]: ...


_planning_read_query_factory: Any = None


def register_planning_read_query_factory(factory: Any) -> None:
    global _planning_read_query_factory
    _planning_read_query_factory = factory


def create_planning_read_query_port(session: Any) -> PlanningReadQueryPort:
    global _planning_read_query_factory
    if _planning_read_query_factory is None:
        import importlib

        importlib.import_module("src.planning.infrastructure.adapters.planning_read_query_adapter")
    assert callable(_planning_read_query_factory)
    res: PlanningReadQueryPort = _planning_read_query_factory(session)
    return res


async def filter_existing_concept_ids(
    session: Any,
    concept_ids: Sequence[str],
) -> set[str]:
    """Return subset of `concept_ids` that exist in Planning's `learning_concepts` table."""
    if not concept_ids:
        return set()
    port = create_planning_read_query_port(session)
    return await port.filter_existing_concept_ids(concept_ids)


async def get_latest_applied_proposal_data(
    session: Any,
    roadmap_id: UUID,
    *,
    limit: int = 3,
) -> list[dict[str, Any]]:
    """Return latest APPLIED (falling back to DRAFT) proposal_data dicts for `roadmap_id`."""
    port = create_planning_read_query_port(session)
    return await port.get_latest_applied_proposal_data(roadmap_id, limit=limit)


@dataclass(frozen=True, slots=True)
class ProposalQualitySignalsDTO:
    """Read-only schedule proposal telemetry counts exposed by Planning for Evaluation."""

    total_proposals: int = 0
    applied_proposals: int = 0
    discarded_proposals: int = 0
    draft_proposals: int = 0
    edited_proposals: int = 0
    total_user_edits: int = 0
    roadmap_ids: tuple[UUID, ...] = ()


@dataclass(frozen=True, slots=True)
class SystemProposalQualitySignalsDTO:
    """Read-only system-wide schedule proposal telemetry counts exposed by Planning for Admin Telemetry (UC-28)."""

    total_proposals: int = 0
    applied_proposals: int = 0
    discarded_proposals: int = 0
    draft_proposals: int = 0
    edited_proposals: int = 0
    total_user_edits: int = 0
    active_users_count: int = 0
    total_roadmaps_count: int = 0
    roadmap_ids: tuple[UUID, ...] = ()


class PlanningQualityTelemetryPort(Protocol):
    """Cross-context read-only query port for ScheduleProposal & Roadmap quality telemetry."""

    async def get_proposal_quality_signals(
        self,
        user_id: UUID,
        *,
        roadmap_id: UUID | None = None,
        since: datetime | None = None,
    ) -> ProposalQualitySignalsDTO: ...

    async def get_system_proposal_quality_signals(
        self,
        *,
        user_id: UUID | None = None,
        roadmap_id: UUID | None = None,
        since: datetime | None = None,
    ) -> SystemProposalQualitySignalsDTO: ...


_planning_quality_telemetry_factory: Any = None


def register_planning_quality_telemetry_factory(factory: Any) -> None:
    global _planning_quality_telemetry_factory
    _planning_quality_telemetry_factory = factory


def create_planning_quality_telemetry_port(session: Any) -> PlanningQualityTelemetryPort:
    global _planning_quality_telemetry_factory
    if _planning_quality_telemetry_factory is None:
        import importlib

        importlib.import_module(
            "src.planning.infrastructure.adapters.planning_quality_telemetry_adapter"
        )
    assert callable(_planning_quality_telemetry_factory)
    res: PlanningQualityTelemetryPort = _planning_quality_telemetry_factory(session)
    return res


class ActiveRoadmapCountQueryPort(Protocol):
    """Read-only batch count of ACTIVE roadmaps per user (Admin UC-26 list)."""

    async def count_active_roadmaps_by_user(self, user_ids: Sequence[UUID]) -> dict[UUID, int]: ...


_active_roadmap_count_factory: Any = None


def register_active_roadmap_count_factory(factory: Any) -> None:
    global _active_roadmap_count_factory
    _active_roadmap_count_factory = factory


def create_active_roadmap_count_query_port(session: Any) -> ActiveRoadmapCountQueryPort:
    global _active_roadmap_count_factory
    if _active_roadmap_count_factory is None:
        import importlib

        importlib.import_module("src.planning.infrastructure.adapters.active_roadmap_count_adapter")
    assert callable(_active_roadmap_count_factory)
    res: ActiveRoadmapCountQueryPort = _active_roadmap_count_factory(session)
    return res
