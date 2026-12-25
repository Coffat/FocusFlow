"""Run the UC-23 worker use case offline with a canned AI strategy."""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from src.account.public_api import LearnerProfileDTO, UserSnapshotDTO
from src.execution.public_api import EvidenceSessionItemDTO, EvidenceTimelineDTO
from src.planning.application.use_cases.overdue_recovery_use_cases import (
    ExecuteOverdueRecoveryUseCase,
)
from src.planning.domain.models.schedule import ScheduleProposal
from tests.helpers.llm_stubs import StubLLMAdapter

CALM_STRATEGY: dict[str, Any] = {
    "daily_load_percent": 100,
    "session_minutes": 60,
    "strategy_title": "Học bù theo nhịp cũ",
    "placement_rationale": "Bạn chỉ lỡ một buổi vì bận nên giữ nguyên nhịp học là phù hợp nhất.",
}


class FakeQuota:
    def __init__(self) -> None:
        self.outcome = "RESERVED"
        self.reserved: list[str] = []
        self.release_reason: str | None = None

    async def reserve_quota(self, user_id: UUID, *, operation_type: str, **_: Any) -> UUID:
        self.reserved.append(operation_type)
        return uuid4()

    async def commit_reservation(self, *_: Any, **__: Any) -> None:
        self.outcome = "COMMITTED"

    async def release_reservation(self, _: UUID, reason: str = "") -> None:
        self.outcome, self.release_reason = "RELEASED", reason

    async def extend_reservation_ttl(self, *_: Any, **__: Any) -> bool:
        return True

    async def record_attempt_usage(self, **_: Any) -> None:
        return None


class _Profile:
    async def get_learner_profile(self, user_id: UUID) -> LearnerProfileDTO:
        return LearnerProfileDTO(user_id=user_id, opt_session_minutes=60)


class _User:
    async def get_user_by_id(self, user_id: UUID) -> UserSnapshotDTO:
        return UserSnapshotDTO(
            id=user_id,
            email="learner@focusflow.vn",
            full_name="Learner",
            timezone="Asia/Ho_Chi_Minh",
            tier="FREE",
            role="LEARNER",
            is_locked=False,
        )


class _Evidence:
    def __init__(self, items: tuple[EvidenceSessionItemDTO, ...]) -> None:
        self._items = items

    async def get_evidence_timeline(self, *_: Any, **__: Any) -> EvidenceTimelineDTO:
        return EvidenceTimelineDTO(items=self._items, total=len(self._items))


async def run_overdue_recovery(
    *,
    user_id: UUID,
    roadmap_id: UUID,
    now: datetime,
    strategy: dict[str, Any] | None = None,
    llm: Any = None,
    quota: FakeQuota | None = None,
    sessions: tuple[EvidenceSessionItemDTO, ...] = (),
    disruption_category: Any = None,
    **deps: Any,
) -> tuple[ScheduleProposal, FakeQuota]:
    quota = quota or FakeQuota()
    wired: dict[str, Any] = {
        "goal_repo": None,
        "schedule_repo": None,
        "block_repo": None,
        "calendar_connection_query_port": None,
        "learner_memory_port": None,
        "learner_profile_port": _Profile(),
        "user_query_port": _User(),
        "execution_query_port": _Evidence(sessions),
        "quota_facade": quota,
        "llm_provider": llm or StubLLMAdapter([strategy or CALM_STRATEGY]),
        **deps,
    }
    proposal = await ExecuteOverdueRecoveryUseCase(**wired).execute(
        job_id=uuid4(),
        user_id=user_id,
        roadmap_id=roadmap_id,
        reservation_id=uuid4(),
        disruption_category=disruption_category,
        now=now,
    )
    return proposal, quota
