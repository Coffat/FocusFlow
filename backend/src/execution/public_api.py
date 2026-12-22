from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Final, Protocol
from uuid import UUID

from src.shared_kernel.domain.events import DomainEvent
from src.shared_kernel.domain.exceptions import DomainError

__all__ = [
    "AnalyticsDailyMetricDTO",
    "AnalyticsSummaryQueryDTO",
    "AnalyticsWeeklyQueryDTO",
    "DagCycleValidator",
    "DagDependencyEdge",
    "DagTaskNode",
    "DagTemporalViolation",
    "DagValidationError",
    "DagValidationResult",
    "DominoTaskScheduleUpdateDTO",
    "EvidenceSessionItemDTO",
    "EvidenceTimelineDTO",
    "ExecutionDashboardPort",
    "ExecutionDashboardQueryPort",
    "ExecutionDayStudyDTO",
    "ExecutionKpiStatsDTO",
    "ExecutionQualitySignalsDTO",
    "ExecutionQualityTelemetryPort",
    "ExecutionScheduleSyncPort",
    "ExecutionTodayTaskDTO",
    "ExistingScheduledTaskDTO",
    "ExistingTaskDependencyDTO",
    "ExportStudySessionDTO",
    "ExportTaskDTO",
    "ExternalCalendarBusyUpdatedEvent",
    "NotificationServicePort",
    "OverdueTaskAlertEvent",
    "ProposedDependencySyncItemDTO",
    "ProposedTaskSyncItemDTO",
    "ScheduleSyncResultDTO",
    "SrlSessionFactsDTO",
    "StudyExecutionQueryPort",
    "StudyExecutionStatsDTO",
    "StudySessionAbandonedEvent",
    "StudySessionCompletedEvent",
    "WeeklyCheckinSummaryDTO",
    "WeeklyExecutionMetricsDTO",
    "WeeklyExecutionMetricsQueryPort",
    "create_execution_dashboard_query_port",
    "create_execution_quality_telemetry_port",
    "create_execution_schedule_sync_port",
    "create_weekly_execution_metrics_port",
    "register_execution_dashboard_factory",
    "register_execution_quality_telemetry_factory",
    "register_execution_sync_factory",
    "register_weekly_execution_metrics_factory",
    "MILESTONE_PROOF_GRADED_EVENT_TYPE",
    "MilestoneEvidenceDTO",
    "MilestoneEvidenceQueryPort",
    "MilestoneTaskEvidenceDTO",
    "TakeawayEvidenceDTO",
    "create_milestone_evidence_port",
    "register_milestone_evidence_factory",
]


class DagValidationError(DomainError):
    """Raised when task dependencies violate DAG acyclic or temporal ordering invariants."""

    def __init__(
        self,
        message: str,
        code: str = "DEPENDENCY_CYCLE_DETECTED",
        cycle_path: list[UUID | str] | None = None,
    ) -> None:
        super().__init__(message=message, code=code)
        self.cycle_path = cycle_path or []


@dataclass(frozen=True, slots=True)
class DagTaskNode:
    """Pure domain representation of a task node for DAG and temporal validation."""

    task_id: UUID | str
    title: str = ""
    scheduled_date: date | None = None
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    task_index: int | None = None


@dataclass(frozen=True, slots=True)
class DagDependencyEdge:
    """Directed prerequisite edge: predecessor_id -> successor_id."""

    predecessor_id: UUID | str
    successor_id: UUID | str
    is_mandatory: bool = True


@dataclass(frozen=True, slots=True)
class DagTemporalViolation:
    """Details of a mandatory dependency where predecessor ends after successor starts."""

    predecessor_id: UUID | str
    successor_id: UUID | str
    predecessor_title: str
    successor_title: str
    predecessor_end_str: str
    successor_start_str: str
    message: str


@dataclass(frozen=True, slots=True)
class DagValidationResult:
    """Result of deterministic DAG validation."""

    is_valid: bool
    has_self_dependency: bool = False
    cycle_path: tuple[UUID | str, ...] = ()
    temporal_violations: tuple[DagTemporalViolation, ...] = ()
    error_messages: tuple[str, ...] = ()


class DagCycleValidator:
    """Pure Python deterministic DAG validator (UC-11 / UC-12 / ADR-009 Tier 2).

    Enforces:
    1. No self-dependency (predecessor_id != successor_id).
    2. No directed cycles (returns exact cycle path if found).
    3. Temporal ordering for mandatory dependencies (is_mandatory=True):
       predecessor's scheduled end must occur on or before successor's scheduled start.
    """

    @classmethod
    def validate(
        cls,
        tasks: Sequence[DagTaskNode],
        dependencies: Sequence[DagDependencyEdge],
    ) -> DagValidationResult:
        node_map: dict[UUID | str, DagTaskNode] = {t.task_id: t for t in tasks}
        error_messages: list[str] = []

        # 1. Check self-dependencies
        for edge in dependencies:
            if edge.predecessor_id == edge.successor_id:
                node = node_map.get(edge.predecessor_id)
                label = node.title if node and node.title else "nhiệm vụ này"
                msg = f"Nhiệm vụ '{label}' không thể tự phụ thuộc vào chính nó."
                return DagValidationResult(
                    is_valid=False,
                    has_self_dependency=True,
                    cycle_path=(edge.predecessor_id, edge.successor_id),
                    error_messages=(msg,),
                )

        # Build adjacency list preserving deterministic insertion order
        adj: dict[UUID | str, list[UUID | str]] = {t.task_id: [] for t in tasks}
        for edge in dependencies:
            adj.setdefault(edge.predecessor_id, [])
            adj.setdefault(edge.successor_id, [])
            if edge.successor_id not in adj[edge.predecessor_id]:
                adj[edge.predecessor_id].append(edge.successor_id)

        # 2. Cycle detection via 3-color DFS to extract exact cycle path
        state: dict[UUID | str, int] = {node_id: 0 for node_id in adj}
        stack: list[UUID | str] = []
        stack_index: dict[UUID | str, int] = {}

        def dfs(u: UUID | str) -> list[UUID | str] | None:
            state[u] = 1
            stack_index[u] = len(stack)
            stack.append(u)

            for v in adj.get(u, []):
                if state.get(v, 0) == 0:
                    cycle = dfs(v)
                    if cycle is not None:
                        return cycle
                elif state.get(v, 0) == 1:
                    start_idx = stack_index[v]
                    return [*stack[start_idx:], v]

            stack.pop()
            stack_index.pop(u, None)
            state[u] = 2
            return None

        for node_id in list(adj.keys()):
            if state[node_id] == 0:
                found_cycle = dfs(node_id)
                if found_cycle is not None:
                    readable = " -> ".join(
                        node_map[nid].title if nid in node_map and node_map[nid].title else str(nid)
                        for nid in found_cycle
                    )
                    msg = f"Phát hiện vòng lặp phụ thuộc giữa các nhiệm vụ: {readable}."
                    return DagValidationResult(
                        is_valid=False,
                        has_self_dependency=False,
                        cycle_path=tuple(found_cycle),
                        error_messages=(msg,),
                    )

        # 3. Temporal ordering for mandatory dependencies
        temporal_violations: list[DagTemporalViolation] = []
        for edge in dependencies:
            if not edge.is_mandatory:
                continue
            pred = node_map.get(edge.predecessor_id)
            succ = node_map.get(edge.successor_id)
            if pred is None or succ is None:
                continue

            if pred.scheduled_end is not None and succ.scheduled_start is not None:
                if pred.scheduled_end > succ.scheduled_start:
                    pred_end_str = pred.scheduled_end.isoformat()
                    succ_start_str = succ.scheduled_start.isoformat()
                    pred_label = pred.title or str(pred.task_id)
                    succ_label = succ.title or str(succ.task_id)
                    msg = (
                        f"Vi phạm thứ tự thời gian bắt buộc: Nhiệm vụ tiền đề '{pred_label}' kết thúc lúc "
                        f"{pred_end_str} sau khi nhiệm vụ kế tiếp '{succ_label}' bắt đầu ({succ_start_str})."
                    )
                    temporal_violations.append(
                        DagTemporalViolation(
                            predecessor_id=edge.predecessor_id,
                            successor_id=edge.successor_id,
                            predecessor_title=pred_label,
                            successor_title=succ_label,
                            predecessor_end_str=pred_end_str,
                            successor_start_str=succ_start_str,
                            message=msg,
                        )
                    )
                    error_messages.append(msg)
                    continue

            if pred.scheduled_date is not None and succ.scheduled_date is not None:
                if pred.scheduled_date > succ.scheduled_date:
                    pred_end_str = pred.scheduled_date.isoformat()
                    succ_start_str = succ.scheduled_date.isoformat()
                    pred_label = pred.title or str(pred.task_id)
                    succ_label = succ.title or str(succ.task_id)
                    msg = (
                        f"Vi phạm thứ tự ngày học bắt buộc: Nhiệm vụ tiền đề '{pred_label}' ({pred_end_str}) "
                        f"xếp sau ngày của nhiệm vụ kế tiếp '{succ_label}' ({succ_start_str})."
                    )
                    temporal_violations.append(
                        DagTemporalViolation(
                            predecessor_id=edge.predecessor_id,
                            successor_id=edge.successor_id,
                            predecessor_title=pred_label,
                            successor_title=succ_label,
                            predecessor_end_str=pred_end_str,
                            successor_start_str=succ_start_str,
                            message=msg,
                        )
                    )
                    error_messages.append(msg)

        if temporal_violations:
            return DagValidationResult(
                is_valid=False,
                has_self_dependency=False,
                cycle_path=(),
                temporal_violations=tuple(temporal_violations),
                error_messages=tuple(error_messages),
            )

        return DagValidationResult(is_valid=True)

    @classmethod
    def assert_valid(
        cls,
        tasks: Sequence[DagTaskNode],
        dependencies: Sequence[DagDependencyEdge],
    ) -> DagValidationResult:
        result = cls.validate(tasks, dependencies)
        if not result.is_valid:
            code = (
                "DEPENDENCY_CYCLE_DETECTED"
                if (result.has_self_dependency or bool(result.cycle_path))
                else "DEPENDENCY_TEMPORAL_ORDER_VIOLATION"
            )
            raise DagValidationError(
                message="; ".join(result.error_messages)
                or "Thứ tự phụ thuộc giữa các nhiệm vụ không hợp lệ.",
                code=code,
                cycle_path=list(result.cycle_path),
            )
        return result


@dataclass(frozen=True, kw_only=True)
class StudySessionCompletedEvent(DomainEvent):
    """Published when a learner finishes a Pomodoro or Stopwatch study session (UC-14)."""

    user_id: UUID
    session_id: UUID
    actual_duration_seconds: int


@dataclass(frozen=True, kw_only=True)
class StudySessionAbandonedEvent(DomainEvent):
    """Published when a stale session is auto-recovered after 5 minutes without heartbeat (UC-15)."""

    user_id: UUID
    session_id: UUID
    recovered_duration_seconds: int


@dataclass(frozen=True, kw_only=True)
class ExternalCalendarBusyUpdatedEvent(DomainEvent):
    """Published when Google Calendar 2-way sync detects updated busy slots (UC-16)."""

    user_id: UUID


@dataclass(frozen=True, kw_only=True)
class OverdueTaskAlertEvent(DomainEvent):
    """Published to outbox when learner has overdue tasks requiring email notification (UC-25, BUSR-23)."""

    user_id: UUID
    email: str
    overdue_task_titles: list[str]
    remaining_reschedule_budget: int
    alert_date: str = ""


@dataclass(frozen=True)
class StudyExecutionStatsDTO:
    """Read-only execution statistics for Evaluation and SRL profile aggregation."""

    user_id: UUID
    completed_sessions_count: int
    total_focus_seconds: int


class StudyExecutionQueryPort(Protocol):
    """Cross-context read-only query port for StudySession metrics."""

    async def get_user_execution_stats(self, user_id: UUID) -> StudyExecutionStatsDTO: ...


@dataclass(frozen=True, slots=True)
class ExistingScheduledTaskDTO:
    """Read-only DTO representing an already-scheduled task from an active roadmap (OS-04 EDF)."""

    task_id: UUID
    roadmap_id: UUID
    milestone_id: UUID
    title: str
    estimated_minutes: int
    scheduled_date: date | None
    scheduled_start: datetime | None
    scheduled_end: datetime | None
    status: str
    roadmap_target_date: date | None = None
    description: str | None = None
    concept_id: str | None = None
    learning_resources: tuple[dict[str, Any], ...] = ()
    task_kind: str = "LEARNING"
    reschedule_count: int = 0


@dataclass(frozen=True, slots=True)
class ExistingTaskDependencyDTO:
    """Read-only DTO representing a persisted TaskDependencyORM edge."""

    predecessor_id: UUID
    successor_id: UUID
    is_mandatory: bool = True


@dataclass(frozen=True, slots=True)
class ProposedTaskSyncItemDTO:
    """Task item from a verified ScheduleProposal to be synced into `tasks` on Apply (UC-08 / UC-12)."""

    task_id: UUID
    milestone_id: UUID
    title: str
    description: str | None = None
    estimated_minutes: int = 30
    scheduled_date: date | None = None
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    concept_id: str | None = None
    learning_resources: tuple[dict[str, Any], ...] = ()
    task_kind: str = "LEARNING"


@dataclass(frozen=True, slots=True)
class ProposedDependencySyncItemDTO:
    """Dependency edge from a verified ScheduleProposal to be synced into `task_dependencies`."""

    predecessor_id: UUID
    successor_id: UUID
    is_mandatory: bool = True


@dataclass(frozen=True, slots=True)
class DominoTaskScheduleUpdateDTO:
    """Per-task schedule update computed by Domino Shift without mutating `reschedule_count` (UC-22)."""

    task_id: UUID
    scheduled_date: date
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None


@dataclass(frozen=True, slots=True)
class ScheduleSyncResultDTO:
    """Summary returned after applying OS-03 Merge / Future Shift on `tasks` and `task_dependencies`."""

    roadmap_id: UUID
    official_schedule_id: UUID
    preserved_completed_tasks_count: int
    replaced_tasks_count: int
    inserted_tasks_count: int
    affected_tasks_count: int
    total_shifted_minutes: int
    total_active_sessions: int
    total_planned_minutes: int
    task_id_remap: Mapping[UUID, UUID] = field(default_factory=dict)


class ExecutionScheduleSyncPort(Protocol):
    """Cross-context facade port exposed by Execution to Planning for EDF conflict checks & OS-03 sync."""

    async def get_tasks_for_roadmaps(
        self,
        roadmap_ids: Sequence[UUID],
        *,
        roadmap_target_dates: Mapping[UUID, date | None] | None = None,
    ) -> list[ExistingScheduledTaskDTO]: ...

    async def get_task_dependencies_for_roadmap(
        self,
        roadmap_id: UUID,
    ) -> list[ExistingTaskDependencyDTO]: ...

    async def get_active_roadmaps_tasks(
        self,
        user_id: UUID,
        exclude_roadmap_id: UUID | None = None,
        *,
        active_roadmap_ids: Sequence[UUID] | None = None,
        roadmap_target_dates: Mapping[UUID, date | None] | None = None,
    ) -> list[ExistingScheduledTaskDTO]: ...

    async def sync_official_schedule_tasks(
        self,
        *,
        roadmap_id: UUID,
        official_schedule_id: UUID,
        proposed_tasks: Sequence[ProposedTaskSyncItemDTO],
        proposed_dependencies: Sequence[ProposedDependencySyncItemDTO],
        now: datetime,
        protected_task_ids: Sequence[UUID] = (),
        rescheduled_task_ids: Sequence[UUID] = (),
    ) -> ScheduleSyncResultDTO: ...

    async def insert_tasks(
        self,
        *,
        roadmap_id: UUID,
        official_schedule_id: UUID,
        tasks: Sequence[ProposedTaskSyncItemDTO],
        now: datetime,
    ) -> int:
        """Add-only insertion (no replace/cancel of existing tasks). Returns inserted count."""
        ...

    async def shift_incomplete_tasks_for_domino(
        self,
        *,
        roadmap_id: UUID,
        shift_days: int,
        now: datetime,
    ) -> int: ...

    async def apply_domino_task_schedule_updates(
        self,
        *,
        roadmap_id: UUID,
        updates: Sequence[DominoTaskScheduleUpdateDTO],
        now: datetime,
    ) -> int: ...

    async def has_active_study_session(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID | None = None,
    ) -> bool: ...


_execution_sync_factory: object = None


def register_execution_sync_factory(factory: object) -> None:
    global _execution_sync_factory
    _execution_sync_factory = factory


def create_execution_schedule_sync_port(session: object) -> ExecutionScheduleSyncPort:
    if _execution_sync_factory is None:
        import importlib

        importlib.import_module("src.execution.infrastructure.adapters")
    assert callable(_execution_sync_factory)
    res: ExecutionScheduleSyncPort = _execution_sync_factory(session)
    return res


@dataclass(frozen=True, slots=True)
class ExecutionTodayTaskDTO:
    id: UUID
    task_code: str
    title: str
    roadmap_title: str
    scheduled_time: str
    pomodoro_estimate: int
    duration_minutes: int
    status: str


@dataclass(frozen=True, slots=True)
class ExecutionKpiStatsDTO:
    monthly_study_seconds: int
    deep_work_seconds: int
    completed_pomodoro_count: int
    streak_days: int
    personal_best_streak: int
    streak_history_last_7_days: list[bool]
    adherence_rate_pct: float
    adherence_delta_pct: float
    overdue_tasks_count: int


@dataclass(frozen=True, slots=True)
class ExecutionDayStudyDTO:
    day_date: date
    day_label: str
    study_hours: float
    is_today: bool


@dataclass(frozen=True, slots=True)
class AnalyticsDailyMetricDTO:
    date: date
    day_label: str
    minutes_studied: int
    pomodoros_completed: int
    sessions_count: int
    is_today: bool = False


@dataclass(frozen=True, slots=True)
class AnalyticsSummaryQueryDTO:
    total_focused_hours: float
    weekly_study_hours: float
    task_completion_rate: float
    plan_adherence_rate: float
    weekly_recovered_learning_sessions: int
    completed_tasks_count: int
    total_tasks_count: int
    active_streak_days: int
    average_focus_score: float
    daily_metrics: tuple[AnalyticsDailyMetricDTO, ...] = ()


@dataclass(frozen=True, slots=True)
class WeeklyCheckinSummaryDTO:
    """Aggregated learner check-in feedback across valid study sessions in a week."""

    checkin_count: int = 0
    avg_focus_level: float | None = None
    avg_perceived_difficulty: float | None = None
    time_sufficiency_counts: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AnalyticsWeeklyQueryDTO:
    week_start: date
    week_end: date
    total_focused_hours: float
    completed_sessions_count: int
    completed_tasks_count: int
    total_scheduled_tasks_count: int
    task_completion_rate: float
    plan_adherence_rate: float
    weekly_recovered_learning_sessions: int
    daily_breakdown: tuple[AnalyticsDailyMetricDTO, ...] = ()
    checkin_summary: WeeklyCheckinSummaryDTO = field(default_factory=WeeklyCheckinSummaryDTO)


@dataclass(frozen=True, slots=True)
class EvidenceSessionItemDTO:
    """Read-only study session evidence item with takeaway, check-in, and task titles."""

    session_id: UUID
    roadmap_id: UUID
    roadmap_title: str | None
    started_at: datetime
    ended_at: datetime | None
    planned_minutes: int
    actual_minutes: int
    status: str
    session_mode: str
    takeaway_content: str | None = None
    takeaway_self_confidence: int | None = None
    checkin_time_sufficiency: str | None = None
    checkin_perceived_difficulty: int | None = None
    checkin_focus_level: int | None = None
    task_titles: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class EvidenceTimelineDTO:
    """Paginated evidence timeline of study sessions for Evaluation analytics."""

    items: tuple[EvidenceSessionItemDTO, ...] = ()
    total: int = 0


@dataclass(frozen=True, slots=True)
class SrlSessionFactsDTO:
    """Persisted execution facts used to aggregate Zimmerman SRL LearnerProfile."""

    total_completed_sessions: int
    completed_durations_mins: tuple[int, ...] = ()
    estimation_ratios: tuple[float, ...] = ()
    session_start_datetimes_utc: tuple[datetime, ...] = ()
    weekly_completion_rate: float = 0.0


@dataclass(frozen=True, slots=True)
class ExportStudySessionDTO:
    """Read-only StudySession snapshot exposed for GDPR data export (FE-MOCK-03)."""

    id: UUID
    roadmap_id: UUID
    session_mode: str
    status: str
    planned_minutes: int
    actual_minutes: int
    started_at: datetime
    ended_at: datetime | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class ExportTaskDTO:
    """Read-only Task snapshot exposed for GDPR data export (FE-MOCK-03)."""

    id: UUID
    roadmap_id: UUID
    milestone_id: UUID
    title: str
    description: str | None
    estimated_minutes: int
    scheduled_date: date | None
    status: str
    completed_at: datetime | None
    created_at: datetime


class ExecutionDashboardQueryPort(Protocol):
    async def get_today_queue(
        self,
        user_id: UUID,
        today: date | None = None,
        *,
        user_timezone: str | None = None,
        now: datetime | None = None,
    ) -> list[ExecutionTodayTaskDTO]: ...

    async def get_7day_study_distribution(
        self,
        user_id: UUID,
        today: date | None = None,
        *,
        user_timezone: str | None = None,
        now: datetime | None = None,
    ) -> list[ExecutionDayStudyDTO]: ...

    async def get_execution_kpis(
        self,
        user_id: UUID,
        today: date | None = None,
        *,
        user_timezone: str | None = None,
        now: datetime | None = None,
    ) -> ExecutionKpiStatsDTO: ...

    async def get_analytics_summary(
        self,
        user_id: UUID,
        roadmap_id: UUID | None = None,
        *,
        user_timezone: str | None = None,
        now: datetime | None = None,
    ) -> AnalyticsSummaryQueryDTO: ...

    async def get_weekly_analytics(
        self,
        user_id: UUID,
        week_start: date | None = None,
        roadmap_id: UUID | None = None,
        *,
        user_timezone: str | None = None,
        now: datetime | None = None,
    ) -> AnalyticsWeeklyQueryDTO: ...

    async def get_evidence_timeline(
        self,
        user_id: UUID,
        roadmap_id: UUID | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> EvidenceTimelineDTO: ...

    async def get_srl_session_facts(self, user_id: UUID) -> SrlSessionFactsDTO: ...

    async def get_user_export_sessions(
        self,
        user_id: UUID,
        *,
        limit: int = 500,
    ) -> tuple[int, list[ExportStudySessionDTO]]: ...

    async def get_user_export_tasks(
        self,
        user_id: UUID,
        *,
        limit: int = 1000,
    ) -> tuple[int, list[ExportTaskDTO]]: ...


ExecutionDashboardPort = ExecutionDashboardQueryPort


_execution_dashboard_factory: object = None


def register_execution_dashboard_factory(factory: object) -> None:
    global _execution_dashboard_factory
    _execution_dashboard_factory = factory


def create_execution_dashboard_query_port(session: object) -> ExecutionDashboardQueryPort:
    global _execution_dashboard_factory
    if _execution_dashboard_factory is None:
        import importlib

        importlib.import_module("src.execution.infrastructure.adapters.execution_dashboard_adapter")
    assert callable(_execution_dashboard_factory)
    res: ExecutionDashboardQueryPort = _execution_dashboard_factory(session)
    return res


@dataclass(frozen=True, slots=True)
class WeeklyExecutionMetricsDTO:
    """Deterministic weekly execution metrics aggregated from StudySession & Task records."""

    completed_minutes: int = 0
    planned_minutes: int = 0
    completed_sessions_count: int = 0
    completed_tasks_count: int = 0
    planned_tasks_count: int = 0
    overdue_tasks_count: int = 0
    adherence_rate_pct: float | None = None
    task_type_breakdown: dict[str, dict[str, int]] = field(default_factory=dict)
    previous_week_completed_minutes: int = 0
    week_over_week_delta_pct: float | None = None
    # Tasks scheduled BEFORE the period that are still open (backlog), kept apart from
    # `overdue_tasks_count` (due inside the period) so a review never blames this week for old debt.
    backlog_overdue_tasks_count: int = 0
    # Remedial / spaced REVISION tasks completed in the period (follow-through on Prove feedback).
    revision_tasks_completed_count: int = 0


class WeeklyExecutionMetricsQueryPort(Protocol):
    """Cross-context read-only query port for Weekly Review deterministic metrics."""

    async def get_roadmap_period_metrics(
        self,
        *,
        user_id: UUID,
        roadmap_id: UUID,
        period_start: date,
        period_end: date,
        timezone: str | None = None,
    ) -> WeeklyExecutionMetricsDTO:
        """Period boundaries are the learner's local midnights (`timezone`, else the profile's).
        The comparison period is the immediately preceding window of the same length."""
        ...


_weekly_execution_metrics_factory: object = None


def register_weekly_execution_metrics_factory(factory: object) -> None:
    global _weekly_execution_metrics_factory
    _weekly_execution_metrics_factory = factory


def create_weekly_execution_metrics_port(session: object) -> WeeklyExecutionMetricsQueryPort:
    global _weekly_execution_metrics_factory
    if _weekly_execution_metrics_factory is None:
        import importlib

        importlib.import_module(
            "src.execution.infrastructure.adapters.weekly_execution_metrics_adapter"
        )
    assert callable(_weekly_execution_metrics_factory)
    res: WeeklyExecutionMetricsQueryPort = _weekly_execution_metrics_factory(session)
    return res


# ---------------------------------------------------------------------------
# Prove Mode evidence (UC-20): tasks + Key Takeaways of one milestone, owner-scoped.
# ---------------------------------------------------------------------------

# Consumer-side contract for the evaluation `MilestoneProofGraded` outbox event.
MILESTONE_PROOF_GRADED_EVENT_TYPE: Final[str] = "MilestoneProofGraded"


@dataclass(frozen=True, slots=True)
class TakeawayEvidenceDTO:
    note_id: UUID
    content: str
    self_confidence: int | None
    alignment_flag: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class MilestoneTaskEvidenceDTO:
    task_id: UUID
    title: str
    status: str
    task_kind: str
    takeaways: tuple[TakeawayEvidenceDTO, ...] = ()


@dataclass(frozen=True, slots=True)
class MilestoneEvidenceDTO:
    milestone_id: UUID
    tasks: tuple[MilestoneTaskEvidenceDTO, ...] = ()

    @property
    def active_tasks(self) -> tuple[MilestoneTaskEvidenceDTO, ...]:
        return tuple(t for t in self.tasks if t.status != "CANCELLED")

    @property
    def all_active_tasks_completed(self) -> bool:
        active = self.active_tasks
        return bool(active) and all(t.status == "COMPLETED" for t in active)

    @property
    def avg_self_confidence(self) -> float | None:
        values = [
            tk.self_confidence
            for t in self.tasks
            for tk in t.takeaways
            if tk.self_confidence is not None
        ]
        return round(sum(values) / len(values), 2) if values else None


class MilestoneEvidenceQueryPort(Protocol):
    """Read-only port: a milestone's tasks and their Key Takeaways for the owning learner.

    Callers MUST have verified that `milestone_id` belongs to `user_id` (planning ownership port);
    takeaway notes are additionally filtered by `user_id`.
    """

    async def get_milestone_evidence(
        self,
        *,
        user_id: UUID,
        milestone_id: UUID,
        max_takeaways_per_task: int = 2,
    ) -> MilestoneEvidenceDTO: ...


_milestone_evidence_factory: object = None


def register_milestone_evidence_factory(factory: object) -> None:
    global _milestone_evidence_factory
    _milestone_evidence_factory = factory


def create_milestone_evidence_port(session: object) -> MilestoneEvidenceQueryPort:
    global _milestone_evidence_factory
    if _milestone_evidence_factory is None:
        import importlib

        importlib.import_module("src.execution.infrastructure.adapters.milestone_evidence_adapter")
    assert callable(_milestone_evidence_factory)
    res: MilestoneEvidenceQueryPort = _milestone_evidence_factory(session)
    return res


class NotificationServicePort(Protocol):
    """Protocol for dispatching user notifications and overdue alerts (UC-25, ACT-07)."""

    async def send_overdue_alert(
        self,
        *,
        user_id: UUID,
        email: str,
        overdue_task_titles: list[str],
        remaining_reschedule_budget: int,
    ) -> None: ...


@dataclass(frozen=True, slots=True)
class ExecutionQualitySignalsDTO:
    """Read-only Task & StudySession telemetry counts exposed by Execution for Evaluation."""

    total_tasks: int = 0
    completed_tasks: int = 0
    cancelled_tasks: int = 0
    rescheduled_tasks: int = 0
    total_sessions: int = 0
    completed_sessions: int = 0
    partial_sessions: int = 0
    cancelled_sessions: int = 0
    mean_actual_to_planned_ratio: float | None = None


class ExecutionQualityTelemetryPort(Protocol):
    """Cross-context read-only query port for Task & StudySession quality telemetry."""

    async def get_execution_quality_signals(
        self,
        user_id: UUID,
        *,
        roadmap_id: UUID | None = None,
        since: datetime | None = None,
    ) -> ExecutionQualitySignalsDTO: ...

    async def get_system_execution_quality_signals(
        self,
        *,
        user_id: UUID | None = None,
        roadmap_id: UUID | None = None,
        since: datetime | None = None,
    ) -> ExecutionQualitySignalsDTO: ...


_execution_quality_telemetry_factory: object = None


def register_execution_quality_telemetry_factory(factory: object) -> None:
    global _execution_quality_telemetry_factory
    _execution_quality_telemetry_factory = factory


def create_execution_quality_telemetry_port(session: object) -> ExecutionQualityTelemetryPort:
    global _execution_quality_telemetry_factory
    if _execution_quality_telemetry_factory is None:
        import importlib

        importlib.import_module(
            "src.execution.infrastructure.adapters.execution_quality_telemetry_adapter"
        )
    assert callable(_execution_quality_telemetry_factory)
    res: ExecutionQualityTelemetryPort = _execution_quality_telemetry_factory(session)
    return res
