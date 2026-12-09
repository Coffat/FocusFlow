"""Deterministic placement + content of remedial REVISION blocks (Prove Mode v2, UC-20).

No LLM involved: the slot comes from the same placement engine used by Domino Shift (availability,
daily caps, other roadmaps, external calendars) and the content is assembled from the graded proof's
Mistake Intelligence, weakest concepts and missed assessment focus points.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from src.account.public_api import AvailabilityQueryPort, CalendarConnectionQueryPort
from src.evaluation.public_api import (
    DominoShiftEnginePort,
    DominoSlotPlacementDTO,
    DominoSlotSearchRequestDTO,
    create_domino_shift_engine,
)
from src.execution.public_api import ExecutionScheduleSyncPort, ExistingScheduledTaskDTO
from src.planning.application.ports.schedule_block_repository_port import (
    ScheduleBlockRepositoryPort,
)
from src.planning.application.services.domino_shift_orchestrator import (
    build_occupied_intervals,
    to_domino_availability,
)
from src.planning.application.services.effective_availability_service import (
    GetEffectiveAvailabilityUseCase,
)
from src.planning.application.services.existing_schedule_occupancy import (
    expand_existing_schedule_occupancy,
)
from src.planning.domain.models.roadmap import Roadmap

REVISION_BLOCK_MINUTES = 20
REVISION_SEARCH_HORIZON_DAYS = 14

# Actionable, evidence-based revision technique per Mistake Intelligence category.
_ADVICE_BY_MISTAKE: dict[str, str] = {
    "MISSING_FOUNDATION": (
        "Ôn lại kiến thức nền tảng tiên quyết trước, rồi tự giải thích lại khái niệm chính."
    ),
    "CONCEPT_MISCONCEPTION": (
        "Viết lại định nghĩa bằng lời của bạn, so sánh với tài liệu gốc và chỉ ra chỗ hiểu sai."
    ),
    "PROCESS_ERROR": "Làm lại từng bước một ví dụ có lời giải, rồi tự làm một bài tương tự.",
    "LACK_OF_PRACTICE": "Làm 2–3 bài luyện tập ngắn, tự kiểm tra (retrieval practice) không xem lại tài liệu.",
}


@dataclass(frozen=True, slots=True)
class RevisionContent:
    title: str
    description: str


def build_revision_content(
    *,
    subject: str,
    mistake_categories: Sequence[str] = (),
    weakest_concepts: Sequence[str] = (),
    focus_points: Sequence[str] = (),
    corrective_action: str | None = None,
    spaced_review: bool = False,
) -> RevisionContent:
    prefix = "Ôn tập ngắt quãng" if spaced_review else "Ôn tập bù"
    title = f"{prefix}: {subject}".strip()[:255]
    lines: list[str] = []
    if focus_points:
        lines.append("Ý cần nắm lại: " + "; ".join(f for f in focus_points[:3] if f))
    if weakest_concepts:
        lines.append("Khái niệm yếu nhất: " + ", ".join(weakest_concepts[:3]))
    for category in dict.fromkeys(mistake_categories):
        advice = _ADVICE_BY_MISTAKE.get(category)
        if advice:
            lines.append(f"- {advice}")
    if spaced_review and not lines:
        lines.append(
            "- Tự nhớ lại (không xem tài liệu) các ý chính, sau đó đối chiếu và ghi lại tóm tắt kiến thức."
        )
    if corrective_action:
        lines.append(f"Gợi ý ôn tập: {corrective_action.strip()}")
    lines.append("Kết thúc buổi ôn bằng một ghi chú ngắn tóm tắt điều bạn đã hiểu lại.")
    return RevisionContent(title=title, description="\n".join(lines))


def _zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name or "UTC")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


class RevisionSlotPlanner:
    """Finds the earliest availability-compliant slot across ALL the learner's active roadmaps."""

    def __init__(
        self,
        *,
        execution_sync_port: ExecutionScheduleSyncPort,
        availability_query_port: AvailabilityQueryPort | None,
        calendar_connection_query_port: CalendarConnectionQueryPort | None = None,
        block_repo: ScheduleBlockRepositoryPort | None = None,
        engine: DominoShiftEnginePort | None = None,
    ) -> None:
        self._sync = execution_sync_port
        self._availability = availability_query_port
        self._calendar = calendar_connection_query_port
        self._blocks = block_repo
        self._engine = engine or create_domino_shift_engine()

    async def find_slot(
        self,
        *,
        user_id: UUID,
        active_roadmaps: Sequence[Roadmap],
        timezone: str,
        earliest_date: date,
        now: datetime,
        duration_minutes: int = REVISION_BLOCK_MINUTES,
        horizon_days: int = REVISION_SEARCH_HORIZON_DAYS,
        earliest_minute: int | None = None,
    ) -> DominoSlotPlacementDTO | None:
        """`earliest_minute` (local minute of `earliest_date`) overrides the "now + 15 min" floor;
        used to re-check that one exact proposed slot is still free at Apply time."""
        roadmap_ids = [r.id for r in active_roadmaps]
        existing: list[ExistingScheduledTaskDTO] = []
        if roadmap_ids:
            existing = await self._sync.get_tasks_for_roadmaps(
                roadmap_ids, roadmap_target_dates={r.id: r.target_date for r in active_roadmaps}
            )
            if self._blocks is not None:
                blocks = await self._blocks.list_by_roadmap_ids(roadmap_ids)
                existing = expand_existing_schedule_occupancy(existing, blocks)

        effective = await GetEffectiveAvailabilityUseCase(
            availability_query_port=self._availability,
            calendar_connection_query_port=self._calendar,
            execution_sync_port=self._sync,
        ).execute(
            user_id=user_id,
            start_date=earliest_date,
            target_date=date.fromordinal(earliest_date.toordinal() + horizon_days),
            timezone=timezone,
            existing_tasks=existing,
        )
        tz = _zone(effective.availability_config.timezone or timezone)
        local_now = now.astimezone(tz)
        first_day_minute = earliest_minute
        if first_day_minute is None and earliest_date == local_now.date():
            first_day_minute = local_now.hour * 60 + local_now.minute + 15
        return self._engine.find_earliest_slot(
            DominoSlotSearchRequestDTO(
                earliest_date=earliest_date,
                duration_minutes=duration_minutes,
                availability=to_domino_availability(effective.availability_config),
                occupied_intervals=build_occupied_intervals(effective, tz=tz),
                horizon_days=horizon_days,
                earliest_minute_on_first_day=first_day_minute,
            )
        )
