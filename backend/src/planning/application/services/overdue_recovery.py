"""Context for the AI recovery strategist and the facts shown next to its draft (UC-23, FR-ADAPT-002)."""

import json
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from src.account.public_api import LearnerMemoryItemSnapshotDTO
from src.execution.public_api import EvidenceSessionItemDTO, ExistingScheduledTaskDTO
from src.planning.application.dtos.planning_dtos import (
    DisruptionCategory,
    OverdueRecoveryStrategyLLMOutput,
)
from src.planning.domain.exceptions.planning_exceptions import (
    PlanningDomainError,
    RescheduleBudgetExhaustedError,
)
from src.planning.domain.models.roadmap import Roadmap, RoadmapStatus
from src.planning.domain.services.validation_types import (
    parse_iso_date,
    safe_parse_iso_datetime,
)
from src.shared_kernel.application.harness.untrusted_context import (
    UntrustedBlockKind,
    format_untrusted_block,
)

RECOVERY_WINDOW_DAYS = 14
STALLED_RESCHEDULE_THRESHOLD = 3  # BUSR-06 / FR-ADAPT-003
_PENDING = ("TODO", "IN_PROGRESS")


def week_start_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def overdue_tasks(
    tasks: Sequence[ExistingScheduledTaskDTO], today: date
) -> list[ExistingScheduledTaskDTO]:
    return [
        t
        for t in tasks
        if t.status in _PENDING and t.scheduled_date is not None and t.scheduled_date < today
    ]


def ensure_recovery_allowed(
    roadmap: Roadmap, tasks: Sequence[ExistingScheduledTaskDTO], today: date
) -> list[ExistingScheduledTaskDTO]:
    """Check the FR-ADAPT-002 preconditions before any AI credit is held."""
    if roadmap.status is not RoadmapStatus.ACTIVE:
        raise PlanningDomainError(
            message="Chỉ có thể dời lịch cho lộ trình đang học.", code="ROADMAP_NOT_ACTIVE"
        )
    late = overdue_tasks(tasks, today)
    if not late:
        raise PlanningDomainError(
            message="Lộ trình này không có bài học nào quá hạn.", code="NO_OVERDUE_TASKS"
        )
    stalled = [t for t in late if t.reschedule_count >= STALLED_RESCHEDULE_THRESHOLD]
    if stalled:
        raise PlanningDomainError(
            message=(
                f"Bài “{stalled[0].title}” đã bị dời {stalled[0].reschedule_count} lần. "
                "Hãy chọn cách xử lý bài này ở trang Nhiệm vụ trước khi dời lịch tiếp."
            ),
            code="TASK_STALLED_INTERVENTION_REQUIRED",
        )
    if roadmap.weekly_reschedules_left_in(week_start_of(today)) <= 0:
        raise RescheduleBudgetExhaustedError()
    return late


def build_recovery_prompt(
    *,
    roadmap: Roadmap,
    tasks: Sequence[ExistingScheduledTaskDTO],
    late: Sequence[ExistingScheduledTaskDTO],
    sessions: Sequence[EvidenceSessionItemDTO],
    memories: Sequence[LearnerMemoryItemSnapshotDTO],
    preferred_session_minutes: int,
    disruption_category: DisruptionCategory | None,
    today: date,
) -> str:
    pending = [t for t in tasks if t.status in _PENDING]
    signals = [
        {
            "completed": s.status == "COMPLETED",
            "planned_minutes": s.planned_minutes,
            "actual_minutes": s.actual_minutes,
            "time_sufficiency": s.checkin_time_sufficiency,
            "perceived_difficulty_1_to_5": s.checkin_perceived_difficulty,
            "focus_level_1_to_5": s.checkin_focus_level,
        }
        for s in sessions
    ]
    facts = {
        "disruption_category": disruption_category or "NOT_PROVIDED",
        "overdue_count": len(late),
        "overdue_minutes": sum(t.estimated_minutes for t in late),
        "oldest_overdue_days": max(
            (today - t.scheduled_date).days for t in late if t.scheduled_date
        ),
        "pending_count": len(pending),
        "pending_minutes": sum(t.estimated_minutes for t in pending),
        "completed_count": sum(1 for t in tasks if t.status == "COMPLETED"),
        "days_until_target": (roadmap.target_date - today).days if roadmap.target_date else None,
        "usual_session_minutes": preferred_session_minutes,
        "recent_checkins_newest_first": signals,
    }
    titles = "\n".join(f"- {t.title} ({t.estimated_minutes} phút)" for t in late[:10])
    parts = [
        "RECOVER_OVERDUE_SCHEDULE",
        format_untrusted_block(UntrustedBlockKind.GOAL_TITLE, roadmap.title),
        f"[RECOVERY_FACTS]\n{json.dumps(facts, ensure_ascii=False)}",
        "Các bài đã lỡ:",
        format_untrusted_block(UntrustedBlockKind.USER_INPUT, titles, multiline=True),
    ]
    if memories:
        known = "\n".join(f"- {m.memory_key}: {m.memory_value}" for m in memories)
        parts += [
            "Điều hệ thống đã ghi nhớ về người học:",
            format_untrusted_block(UntrustedBlockKind.LEARNER_REFLECTION, known, multiline=True),
        ]
    return "\n".join(parts)


def summarize_recovery(
    *,
    strategy: OverdueRecoveryStrategyLLMOutput,
    disruption_category: DisruptionCategory | None,
    light_load_relaxed: bool,
    unscheduled_count: int,
    before: Sequence[ExistingScheduledTaskDTO],
    after_blocks: Sequence[Mapping[str, Any]],
    today: date,
    timezone: str,
    reschedules_left_after_apply: int,
) -> dict[str, Any]:
    """Everything the learner weighs before applying. Computed here, never taken from the AI."""
    tz = ZoneInfo(timezone)
    window_end = today + timedelta(days=RECOVERY_WINDOW_DAYS - 1)
    pending = [t for t in before if t.status in _PENDING and t.scheduled_date is not None]
    old_days = [t.scheduled_date for t in pending if t.scheduled_date is not None]
    blocks = [(d, b) for b in after_blocks if (d := parse_iso_date(b.get("block_date")))]
    starts = [s for _, b in blocks if (s := safe_parse_iso_datetime(b.get("scheduled_start")))]
    new_end = max((d for d, _ in blocks), default=None)
    slip = (new_end - max(old_days)).days if new_end is not None and old_days else 0
    next_start: datetime | None = min(starts, default=None)
    title, rationale = strategy.strategy_title, strategy.placement_rationale
    # The AI writes before the solver runs, so its words are replaced when the plan had to differ.
    if unscheduled_count > 0:
        title = "Chưa đủ giờ để học bù hết trước hạn"
        rationale = (
            f"Còn {unscheduled_count} bài chưa có chỗ trước ngày mục tiêu, dù đã dùng hết giờ "
            "rảnh có thể xếp. Bạn có thể lùi ngày mục tiêu, thêm giờ rảnh hoặc bớt nội dung rồi "
            "dời lịch lại."
        )
    elif light_load_relaxed:
        title = "Học bù theo nhịp bình thường"
        rationale = (
            "AI đề xuất học nhẹ hơn trong hai tuần tới, nhưng như vậy không đủ chỗ trước ngày mục "
            "tiêu. Các buổi học bù vì thế được xếp theo mức học bình thường của bạn."
        )
    return {
        "disruption_category": disruption_category,
        "strategy_title": title,
        "placement_rationale": rationale,
        "daily_load_percent": 100 if light_load_relaxed else strategy.daily_load_percent,
        "light_load_relaxed": light_load_relaxed,
        "unscheduled_count": unscheduled_count,
        "session_minutes": strategy.session_minutes,
        "window_days": RECOVERY_WINDOW_DAYS,
        "window_minutes_before": sum(
            t.estimated_minutes
            for t in pending
            if t.scheduled_date is not None and today <= t.scheduled_date <= window_end
        ),
        "window_minutes_after": sum(
            int(b.get("scheduled_duration_minutes") or 0)
            for d, b in blocks
            if today <= d <= window_end
        ),
        "deadline_slip_days": max(0, slip),
        "weekly_reschedules_left_after_apply": reschedules_left_after_apply,
        "next_session_start": next_start.astimezone(tz).isoformat() if next_start else None,
    }
