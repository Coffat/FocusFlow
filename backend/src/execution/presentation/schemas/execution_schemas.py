from datetime import date, datetime, time
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.execution.domain.models.study_session import MAX_REPORTED_SESSION_MINUTES
from src.execution.domain.models.task import (
    MICRO_STEP_MAX_COUNT,
    MICRO_STEP_MAX_MINUTES,
    MICRO_STEP_MIN_COUNT,
    MICRO_STEP_MIN_MINUTES,
)
from src.execution.domain.services.takeaway_guard import MAX_TAKEAWAY_CHARS

_KNOWLEDGE_SOURCE_REF_PREFIX = "#knowledge-source-"


def _is_valid_knowledge_source_ref(cleaned: str) -> bool:
    if not cleaned.startswith(_KNOWLEDGE_SOURCE_REF_PREFIX):
        return False
    raw_id = cleaned[len(_KNOWLEDGE_SOURCE_REF_PREFIX) :]
    if not raw_id or raw_id != raw_id.strip():
        return False
    try:
        return str(UUID(raw_id)) == raw_id.lower()
    except ValueError:
        return False


class TaskLearningResourceSchema(BaseModel):
    model_config = ConfigDict(extra="allow")

    title: str = Field(..., min_length=1, max_length=255)
    url: str = Field(..., min_length=1, max_length=2048)
    type: str = Field(default="DOCS", max_length=40)
    description: str | None = Field(default=None, max_length=1000)

    @field_validator("url")
    @classmethod
    def _validate_safe_http_url(cls, value: str) -> str:
        cleaned = value.strip()
        if _is_valid_knowledge_source_ref(cleaned):
            return cleaned
        parsed = urlsplit(cleaned)
        scheme = (parsed.scheme or "").lower()
        if scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("Liên kết tài liệu học tập phải bắt đầu bằng http:// hoặc https://.")
        return cleaned


class TaskResponse(BaseModel):
    id: UUID
    roadmap_id: UUID
    milestone_id: UUID
    official_schedule_id: UUID | None = None
    parent_task_id: UUID | None = None
    concept_id: str | None = None
    title: str
    description: str | None = None
    estimated_minutes: int
    learning_resources: list[dict[str, object]] = Field(default_factory=list)
    scheduled_date: date | None = None
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    status: str
    completed_at: datetime | None = None
    reschedule_count: int
    is_overdue: bool
    is_blocked: bool
    is_stalled: bool
    predecessor_ids: list[UUID] = Field(default_factory=list)
    roadmap_title: str | None = None
    priority_rank: int | None = None
    out_degree: int | None = None
    milestone_sequence: int | None = None
    milestone_title: str | None = None
    learning_outcomes: list[str] = Field(default_factory=list)
    completion_criteria: str | None = None
    created_at: datetime
    updated_at: datetime


class MicroStepSchema(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1000)
    estimated_minutes: int = Field(..., ge=MICRO_STEP_MIN_MINUTES, le=MICRO_STEP_MAX_MINUTES)


class MicroStepSuggestionResponse(BaseModel):
    steps: list[MicroStepSchema]
    rationale: str
    remaining_minutes: int = Field(
        description="Minutes that stay on the original task after these steps"
    )


class SplitTaskRequest(BaseModel):
    steps: list[MicroStepSchema] = Field(
        ..., min_length=MICRO_STEP_MIN_COUNT, max_length=MICRO_STEP_MAX_COUNT
    )


class SplitTaskResponse(BaseModel):
    steps: list[TaskResponse]
    original_task: TaskResponse


class CreateTaskRequest(BaseModel):
    roadmap_id: UUID
    milestone_id: UUID
    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    estimated_minutes: int = 30
    scheduled_date: date | None = None
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    concept_id: str | None = None
    learning_resources: list[TaskLearningResourceSchema] = Field(default_factory=list)
    confirm_soft_overflow: bool = False


class UpdateTaskRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    estimated_minutes: int | None = None
    learning_resources: list[TaskLearningResourceSchema] | None = None


class CompleteTaskRequest(BaseModel):
    takeaway: str | None = None
    self_confidence: int | None = Field(default=None, ge=1, le=5)


class ReopenTaskRequest(BaseModel):
    scheduled_date: date | None = None
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    confirm_soft_overflow: bool = False


class RescheduleTaskRequest(BaseModel):
    scheduled_date: date | None = None
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    reason: str | None = None
    allow_stalled_commitment: bool = False
    confirm_soft_overflow: bool = False


class BatchBacklogRequest(BaseModel):
    task_ids: list[UUID] = Field(..., min_length=1, max_length=100)
    allow_stalled_commitment: bool = False


class BatchBacklogResponse(BaseModel):
    moved_tasks: list[TaskResponse] = Field(default_factory=list)
    skipped_task_ids: list[UUID] = Field(default_factory=list)
    skipped_reasons: dict[str, str] = Field(default_factory=dict)


class AddTaskDependencyRequest(BaseModel):
    predecessor_id: UUID
    is_mandatory: bool = True


class TaskDependencyResponse(BaseModel):
    id: UUID
    predecessor_id: UUID
    successor_id: UUID
    roadmap_id: UUID
    is_mandatory: bool
    created_at: datetime


class WeeklyScheduleItemResponse(BaseModel):
    block_id: UUID
    roadmap_id: UUID
    roadmap_title: str
    roadmap_status: str
    official_schedule_id: UUID
    task_id: UUID | None = None
    sequence_in_task: int
    block_type: str
    block_date: date
    start_time: datetime
    end_time: datetime
    scheduled_duration_minutes: int
    block_status: str
    sync_status: str
    is_protected: bool
    placement_rationale: str | None = None
    task: TaskResponse | None = None


class AvailabilityWindowResponse(BaseModel):
    day_of_week: int
    day_name: str
    start_time: time
    end_time: time
    energy_level: str = "MEDIUM"
    end_day_offset: int = 0
    slot_type: str = "ALLOWED"


class ExternalBusyBlockResponse(BaseModel):
    start_at: datetime
    end_at: datetime
    summary: str = "Lịch bận"
    source: str = "GOOGLE_CALENDAR"


class WeeklyScheduleResponse(BaseModel):
    week_start: date
    week_end: date
    items: list[WeeklyScheduleItemResponse] = Field(default_factory=list)
    availability_mode: str | None = None
    daily_capacity_minutes: int | None = None
    daily_capacity_by_day: dict[str, int] = Field(default_factory=dict)
    availability_windows: list[AvailabilityWindowResponse] = Field(default_factory=list)
    external_busy_blocks: list[ExternalBusyBlockResponse] = Field(default_factory=list)


class SessionTaskResponse(BaseModel):
    id: UUID
    session_id: UUID
    task_id: UUID
    allocated_minutes: int
    actual_minutes: int
    status_after_session: str
    notes: str | None = None


class StudyNoteResponse(BaseModel):
    id: UUID
    note_type: str
    content: str
    self_confidence: int | None = None
    alignment_flag: str
    verification_status: str
    created_at: datetime
    updated_at: datetime


class StudySessionResponse(BaseModel):
    id: UUID
    user_id: UUID
    roadmap_id: UUID
    started_at: datetime
    ended_at: datetime | None = None
    planned_minutes: int
    actual_minutes: int
    status: str
    last_heartbeat_at: datetime
    session_mode: str
    pending_takeaway: bool
    checkin_time_sufficiency: str | None = None
    checkin_perceived_difficulty: int | None = None
    checkin_focus_level: int | None = None
    scratchpad_content: str = ""
    takeaway_content: str | None = None
    takeaway_self_confidence: int | None = None
    session_tasks: list[SessionTaskResponse] = Field(default_factory=list)
    notes: list[StudyNoteResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class StartSessionRequest(BaseModel):
    task_ids: list[UUID] = Field(..., min_length=1)
    session_mode: Literal["STANDARD", "MVS"] = "STANDARD"
    planned_minutes: int | None = None


class HeartbeatSessionRequest(BaseModel):
    actual_minutes: int | None = Field(default=None, ge=0, le=MAX_REPORTED_SESSION_MINUTES)
    scratchpad_content: str | None = None


class FinalizeSessionRequest(BaseModel):
    early_stop: bool = False
    completed_task_ids: list[UUID] = Field(default_factory=list)
    takeaway: str | None = Field(default=None, max_length=MAX_TAKEAWAY_CHARS)
    self_confidence: int | None = Field(default=None, ge=1, le=5)
    scratchpad_content: str | None = None
    actual_minutes: int | None = Field(default=None, ge=0, le=MAX_REPORTED_SESSION_MINUTES)
    checkin_time_sufficiency: Literal["TOO_SHORT", "JUST_RIGHT", "TOO_LONG"] | None = None
    checkin_perceived_difficulty: int | None = Field(default=None, ge=1, le=5)
    checkin_focus_level: int | None = Field(default=None, ge=1, le=5)


class ResolveTakeawayRequest(BaseModel):
    takeaway: str = Field(max_length=MAX_TAKEAWAY_CHARS)
    self_confidence: int | None = Field(default=None, ge=1, le=5)


class TodayFocusResponse(BaseModel):
    local_date: date
    active_session: StudySessionResponse | None = None
    pending_takeaway_session: StudySessionResponse | None = None
    focus_task: TaskResponse | None = None
    today_queue: list[TaskResponse] = Field(default_factory=list)
    overdue_tasks_count: int = 0
    completed_sessions_today: int = 0
    studied_minutes_today: int = 0


class StickyNoteResponse(BaseModel):
    id: UUID
    task_id: UUID | None = None
    title: str = ""
    body: str = ""
    color: str = "cream"
    pinned: bool = True
    pos_x: float | None = None
    pos_y: float | None = None
    z_index: int | None = None
    origin_session_id: str | None = None
    created_at: datetime
    updated_at: datetime


class CreateStickyNoteRequest(BaseModel):
    title: str = Field(default="", max_length=200)
    body: str = Field(default="", max_length=5000)
    color: Literal["cream", "pink", "sage", "blue", "amber", "lavender"] = "cream"
    pinned: bool = True
    pos_x: float | None = None
    pos_y: float | None = None
    z_index: int | None = None
    origin_session_id: str | None = None
    task_id: UUID | None = None


class UpdateStickyNoteRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    body: str | None = Field(default=None, max_length=5000)
    color: Literal["cream", "pink", "sage", "blue", "amber", "lavender"] | None = None
    pinned: bool | None = None
    pos_x: float | None = None
    pos_y: float | None = None
    z_index: int | None = None


class ParkingThoughtSchema(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    text: str = Field(..., min_length=1, max_length=500)
    created_at: str | None = None


class WorkspaceStudioConfigResponse(BaseModel):
    scene: str = "lofi-night"
    clock_style: str = "ring"
    clock_size: str = "lg"
    show_seconds: bool = True
    show_in_tab_title: bool = True
    tab_guard_enabled: bool = True
    zen_lock_enabled: bool = False
    blocklist: list[str] = Field(
        default_factory=lambda: ["facebook.com", "youtube.com", "tiktok.com"]
    )
    parking_lot: list[ParkingThoughtSchema] = Field(default_factory=list)
    updated_at: datetime | None = None


class UpdateWorkspaceStudioConfigRequest(BaseModel):
    scene: Literal["architectural", "lofi-night", "rain", "cafe", "library"] = "lofi-night"
    clock_style: Literal["editorial", "ring", "flip", "minimal"] = "ring"
    clock_size: Literal["md", "lg"] = "lg"
    show_seconds: bool = True
    show_in_tab_title: bool = True
    tab_guard_enabled: bool = True
    zen_lock_enabled: bool = False
    blocklist: list[str] = Field(
        default_factory=lambda: ["facebook.com", "youtube.com", "tiktok.com"]
    )
    parking_lot: list[ParkingThoughtSchema] = Field(default_factory=list)
