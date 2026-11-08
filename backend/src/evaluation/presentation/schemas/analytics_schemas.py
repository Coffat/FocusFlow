from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, Field


class AnalyticsDailyMetricResponse(BaseModel):
    date: date
    day_label: str
    minutes_studied: int
    pomodoros_completed: int
    sessions_count: int
    is_today: bool = False


class AnalyticsSummaryResponse(BaseModel):
    total_focused_hours: float
    weekly_study_hours: float
    task_completion_rate: float
    plan_adherence_rate: float
    weekly_recovered_learning_sessions: int
    completed_tasks_count: int
    total_tasks_count: int
    active_streak_days: int
    average_focus_score: float
    daily_metrics: list[AnalyticsDailyMetricResponse] = Field(default_factory=list)


class AnalyticsWeeklyCheckinSummaryResponse(BaseModel):
    checkin_count: int = 0
    avg_focus_level: float | None = None
    avg_perceived_difficulty: float | None = None
    time_sufficiency_counts: dict[str, int] = Field(default_factory=dict)


class AnalyticsWeeklyResponse(BaseModel):
    week_start: date
    week_end: date
    total_focused_hours: float
    completed_sessions_count: int
    completed_tasks_count: int
    total_scheduled_tasks_count: int
    task_completion_rate: float
    plan_adherence_rate: float
    weekly_recovered_learning_sessions: int
    daily_breakdown: list[AnalyticsDailyMetricResponse] = Field(default_factory=list)
    checkin_summary: AnalyticsWeeklyCheckinSummaryResponse = Field(
        default_factory=AnalyticsWeeklyCheckinSummaryResponse
    )


class EvidenceSessionItemResponse(BaseModel):
    session_id: UUID
    roadmap_id: UUID
    roadmap_title: str | None = None
    started_at: datetime
    ended_at: datetime | None = None
    planned_minutes: int
    actual_minutes: int
    status: str
    session_mode: str
    takeaway_content: str | None = None
    takeaway_self_confidence: int | None = None
    checkin_time_sufficiency: str | None = None
    checkin_perceived_difficulty: int | None = None
    checkin_focus_level: int | None = None
    task_titles: list[str] = Field(default_factory=list)


class EvidenceTimelineResponse(BaseModel):
    items: list[EvidenceSessionItemResponse] = Field(default_factory=list)
    total: int = 0
