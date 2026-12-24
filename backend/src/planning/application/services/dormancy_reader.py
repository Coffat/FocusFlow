"""Read the derived DORMANT flag (SRS §3.4) for one learner's roadmaps."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from src.account.public_api import UserQueryPort
from src.evaluation.public_api import PauseRecordPort
from src.planning.domain.models.roadmap import Roadmap, RoadmapStatus
from src.planning.domain.services.dormancy import DORMANT_AFTER_DAYS, idle_study_days


@dataclass(frozen=True, slots=True)
class DormancyDTO:
    is_dormant: bool = False
    idle_days: int = 0


class RoadmapDormancyReader:
    def __init__(
        self, *, pause_record_port: PauseRecordPort, user_query_port: UserQueryPort
    ) -> None:
        self._pauses = pause_record_port
        self._users = user_query_port

    async def read(
        self, *, user_id: UUID, roadmaps: Sequence[Roadmap], now: datetime
    ) -> Mapping[UUID, DormancyDTO]:
        active = [r for r in roadmaps if r.status is RoadmapStatus.ACTIVE]
        if not active:
            return {}
        user = await self._users.get_user_by_id(user_id)
        tz = ZoneInfo(user.timezone if user is not None and user.timezone else "Asia/Ho_Chi_Minh")
        today = now.astimezone(tz).date()
        periods: dict[UUID, list[tuple[date, date]]] = {}
        for pause in await self._pauses.list_past_pauses([r.id for r in active]):
            periods.setdefault(pause.roadmap_id, []).append(
                (pause.pause_start_date, pause.pause_end_date)
            )
        result: dict[UUID, DormancyDTO] = {}
        for roadmap in active:
            if roadmap.last_study_activity_at is not None:
                last = roadmap.last_study_activity_at.astimezone(tz).date()
            else:
                # Never studied: the clock starts when the roadmap could first be studied.
                created = roadmap.created_at.astimezone(tz).date()
                last = max(created, roadmap.start_date or created)
            idle = idle_study_days(
                last_activity=last, today=today, pauses=periods.get(roadmap.id, ())
            )
            result[roadmap.id] = DormancyDTO(idle >= DORMANT_AFTER_DAYS, idle)
        return result
