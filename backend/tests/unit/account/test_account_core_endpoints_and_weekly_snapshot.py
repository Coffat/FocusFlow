from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID, uuid4

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI
from httpx import ASGITransport

from src.account.application.use_cases.calendar import ExportUserCalendarIcsUseCase
from src.account.application.use_cases.learner_memory import ListConceptMasteriesUseCase
from src.account.domain.models.calendar_connection import CalendarConnection
from src.account.domain.models.learner_memory import (
    LearnerConceptMastery,
    LearnerMemoryItem,
    MemoryCategory,
    MemoryEpistemicLevel,
    MemoryStatus,
)
from src.account.domain.ports.calendar_provider_port import (
    CalendarProviderError,
    CalendarTimeInterval,
)
from src.account.infrastructure.adapters.weekly_availability_query_adapter import (
    SqlAlchemyWeeklyAvailabilityQueryAdapter,
)
from src.account.presentation.calendar_router import router as calendar_router
from src.account.presentation.deps import (
    get_current_learner_id,
    get_export_user_calendar_ics_use_case,
    get_list_concept_masteries_use_case,
)
from src.account.presentation.routers import router as account_router
from src.account.public_api import (
    ExternalCalendarBusyBlockDTO,
    WeeklyAvailabilitySnapshotDTO,
    WeeklyAvailabilityWindowDTO,
    get_weekly_availability_snapshot,
)
from src.planning.public_api import (
    ExecutionWeekScheduleBlockDTO,
    MilestoneExecutionContextDTO,
    RoadmapExecutionContextDTO,
)
from src.shared_kernel.infrastructure.security.encryption import encrypt_token

# ---------------------------------------------------------------------------
# Shared fakes for unit tests
# ---------------------------------------------------------------------------


@dataclass
class _FakeUser:
    id: UUID
    timezone: str = "Asia/Ho_Chi_Minh"


class _FakeUserRepo:
    def __init__(self, users: dict[UUID, _FakeUser]) -> None:
        self._users = users

    async def find_by_id(self, user_id: UUID) -> Any:
        return self._users.get(user_id)

    async def find_by_email(self, email: str) -> Any:
        del email
        return None

    async def save(self, user: Any) -> Any:
        return user

    async def delete(self, user_id: UUID) -> bool:
        del user_id
        return False


class _FakePlanningBridge:
    def __init__(
        self,
        *,
        blocks_by_user: dict[UUID, list[ExecutionWeekScheduleBlockDTO]] | None = None,
        roadmaps_by_user: dict[UUID, list[RoadmapExecutionContextDTO]] | None = None,
        milestones_by_roadmap: dict[UUID, dict[UUID, MilestoneExecutionContextDTO]] | None = None,
    ) -> None:
        self._blocks_by_user = blocks_by_user or {}
        self._roadmaps_by_user = roadmaps_by_user or {}
        self._milestones_by_roadmap = milestones_by_roadmap or {}
        self.requested_user_ids: list[UUID] = []

    async def get_week_schedule_blocks(
        self,
        user_id: UUID,
        start_date: date,
        end_date: date,
    ) -> list[ExecutionWeekScheduleBlockDTO]:
        del start_date, end_date
        self.requested_user_ids.append(user_id)
        return list(self._blocks_by_user.get(user_id, []))

    async def get_user_roadmaps_context(
        self,
        user_id: UUID,
        roadmap_id: UUID | None = None,
    ) -> list[RoadmapExecutionContextDTO]:
        roadmaps = self._roadmaps_by_user.get(user_id, [])
        if roadmap_id is not None:
            return [rm for rm in roadmaps if rm.roadmap_id == roadmap_id]
        return list(roadmaps)

    async def get_milestones_context(
        self,
        roadmap_ids: Sequence[UUID],
    ) -> dict[UUID, MilestoneExecutionContextDTO]:
        merged: dict[UUID, MilestoneExecutionContextDTO] = {}
        for rid in roadmap_ids:
            merged.update(self._milestones_by_roadmap.get(rid, {}))
        return merged


class _FakeLearnerMemoryRepo:
    def __init__(
        self,
        *,
        memories_by_user: dict[UUID, list[LearnerMemoryItem]] | None = None,
        masteries_by_user: dict[UUID, list[LearnerConceptMastery]] | None = None,
    ) -> None:
        self._memories_by_user = memories_by_user or {}
        self._masteries_by_user = masteries_by_user or {}

    async def list_active(self, user_id: UUID) -> list[LearnerMemoryItem]:
        return [
            m
            for m in self._memories_by_user.get(user_id, [])
            if m.status is not MemoryStatus.REJECTED
        ]

    async def get_owned(self, memory_id: UUID, user_id: UUID) -> LearnerMemoryItem | None:
        for item in self._memories_by_user.get(user_id, []):
            if item.id == memory_id:
                return item
        return None

    async def save(self, item: LearnerMemoryItem) -> LearnerMemoryItem:
        self._memories_by_user.setdefault(item.user_id, []).append(item)
        return item

    async def has_rejected_key(self, user_id: UUID, memory_key: str) -> bool:
        return any(
            m.memory_key == memory_key and m.status is MemoryStatus.REJECTED
            for m in self._memories_by_user.get(user_id, [])
        )

    async def reset_profile(self, user_id: UUID) -> None:
        self._memories_by_user.pop(user_id, None)
        self._masteries_by_user.pop(user_id, None)

    async def list_concept_masteries(
        self,
        user_id: UUID,
        concept_keys: Sequence[str] | None = None,
    ) -> list[LearnerConceptMastery]:
        items = list(self._masteries_by_user.get(user_id, []))
        if concept_keys:
            allowed = set(concept_keys)
            items = [m for m in items if m.concept_key in allowed]
        return sorted(items, key=lambda m: m.updated_at, reverse=True)


# ---------------------------------------------------------------------------
# 1. Direct ICS Export tests (GET /api/v1/account/calendar/export.ics)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_export_user_calendar_ics_renders_only_owner_active_official_blocks() -> None:
    owner_id = uuid4()
    other_id = uuid4()
    active_block_id = uuid4()
    paused_block_id = uuid4()
    other_block_id = uuid4()
    now = datetime(2026, 5, 10, 8, 0, tzinfo=UTC)

    bridge = _FakePlanningBridge(
        blocks_by_user={
            owner_id: [
                ExecutionWeekScheduleBlockDTO(
                    id=active_block_id,
                    roadmap_id=uuid4(),
                    roadmap_title="System Design",
                    roadmap_status="ACTIVE",
                    official_schedule_id=uuid4(),
                    task_id=uuid4(),
                    sequence_in_task=1,
                    block_type="STUDY",
                    block_date=date(2026, 5, 11),
                    start_time=datetime(2026, 5, 11, 2, 0, tzinfo=UTC),
                    end_time=datetime(2026, 5, 11, 3, 0, tzinfo=UTC),
                    scheduled_duration_minutes=60,
                    is_protected=False,
                    status="PLANNED",
                    sync_status="PENDING",
                    placement_rationale="Deep work morning block",
                ),
                ExecutionWeekScheduleBlockDTO(
                    id=paused_block_id,
                    roadmap_id=uuid4(),
                    roadmap_title="Paused Course",
                    roadmap_status="PAUSED",
                    official_schedule_id=uuid4(),
                    task_id=uuid4(),
                    sequence_in_task=1,
                    block_type="STUDY",
                    block_date=date(2026, 5, 11),
                    start_time=datetime(2026, 5, 11, 5, 0, tzinfo=UTC),
                    end_time=datetime(2026, 5, 11, 6, 0, tzinfo=UTC),
                    scheduled_duration_minutes=60,
                    is_protected=False,
                    status="PLANNED",
                    sync_status="PENDING",
                ),
            ],
            other_id: [
                ExecutionWeekScheduleBlockDTO(
                    id=other_block_id,
                    roadmap_id=uuid4(),
                    roadmap_title="Other User Secret Roadmap",
                    roadmap_status="ACTIVE",
                    official_schedule_id=uuid4(),
                    task_id=uuid4(),
                    sequence_in_task=1,
                    block_type="STUDY",
                    block_date=date(2026, 5, 11),
                    start_time=datetime(2026, 5, 11, 7, 0, tzinfo=UTC),
                    end_time=datetime(2026, 5, 11, 8, 0, tzinfo=UTC),
                    scheduled_duration_minutes=60,
                    is_protected=False,
                    status="PLANNED",
                    sync_status="PENDING",
                ),
            ],
        }
    )
    user_repo = _FakeUserRepo({owner_id: _FakeUser(id=owner_id, timezone="Asia/Ho_Chi_Minh")})

    use_case = ExportUserCalendarIcsUseCase(
        user_repo=user_repo,  # type: ignore[arg-type]
        planning_bridge=bridge,  # type: ignore[arg-type]
    )
    ics_text = await use_case.execute(user_id=owner_id, now=now)

    assert bridge.requested_user_ids == [owner_id]
    assert "\r\n" in ics_text
    assert "BEGIN:VCALENDAR\r\n" in ics_text
    assert "END:VCALENDAR\r\n" in ics_text
    assert "X-WR-TIMEZONE:Asia/Ho_Chi_Minh" in ics_text
    assert f"UID:{active_block_id}@focusflow.app" in ics_text
    assert "SUMMARY:[FocusFlow] System Design - Buổi học" in ics_text
    assert "DESCRIPTION:Deep work morning block" in ics_text
    assert f"UID:{paused_block_id}@focusflow.app" not in ics_text
    assert f"UID:{other_block_id}@focusflow.app" not in ics_text


@pytest.mark.asyncio
async def test_export_calendar_ics_endpoint_headers_and_auth() -> None:
    owner_id = uuid4()
    block_id = uuid4()
    bridge = _FakePlanningBridge(
        blocks_by_user={
            owner_id: [
                ExecutionWeekScheduleBlockDTO(
                    id=block_id,
                    roadmap_id=uuid4(),
                    roadmap_title="Distributed Systems",
                    roadmap_status="ACTIVE",
                    official_schedule_id=uuid4(),
                    task_id=uuid4(),
                    sequence_in_task=1,
                    block_type="STUDY",
                    block_date=date(2026, 5, 12),
                    start_time=datetime(2026, 5, 12, 1, 0, tzinfo=UTC),
                    end_time=datetime(2026, 5, 12, 2, 0, tzinfo=UTC),
                    scheduled_duration_minutes=60,
                    is_protected=False,
                    status="PLANNED",
                    sync_status="PENDING",
                )
            ]
        }
    )
    user_repo = _FakeUserRepo({owner_id: _FakeUser(id=owner_id, timezone="UTC")})
    uc = ExportUserCalendarIcsUseCase(
        user_repo=user_repo,  # type: ignore[arg-type]
        planning_bridge=bridge,  # type: ignore[arg-type]
    )

    test_app = FastAPI()
    test_app.include_router(calendar_router)
    test_app.dependency_overrides[get_current_learner_id] = lambda: owner_id
    test_app.dependency_overrides[get_export_user_calendar_ics_use_case] = lambda: uc

    async with httpx.AsyncClient(
        transport=ASGITransport(app=test_app), base_url="http://test"
    ) as client:
        resp = await client.get("/api/v1/account/calendar/export.ics")

    assert resp.status_code == 200
    assert resp.headers["content-type"] == "text/calendar; charset=utf-8"
    assert resp.headers["content-disposition"] == 'attachment; filename="focusflow-schedule.ics"'
    assert resp.headers["cache-control"] == "no-store, private"
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert "BEGIN:VCALENDAR" in resp.text
    assert f"UID:{block_id}@focusflow.app" in resp.text


# ---------------------------------------------------------------------------
# 2. Concept Masteries endpoint & use case tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_concept_masteries_calibration_gap_and_illusion_detection() -> None:
    user_id = uuid4()
    roadmap_id = uuid4()
    other_roadmap_id = uuid4()
    m1_id = uuid4()
    m2_id = uuid4()
    m3_id = uuid4()
    now = datetime.now(UTC)

    masteries = [
        # Illusion of competence: self-confidence 0.85 (85%) vs mastery 0.45 (45%) => gap +40.0
        LearnerConceptMastery(
            user_id=user_id,
            concept_key=f"milestone:{m1_id}",
            mastery_score=0.45,
            evidence_count=2,
            last_evidence_type="PROVE_MODE",
            updated_at=now,
        ),
        # Well-calibrated mastery: confidence 0.90 (90%) vs mastery 0.85 (85%) => gap +5.0, not illusion
        LearnerConceptMastery(
            user_id=user_id,
            concept_key=f"milestone:{m2_id}",
            mastery_score=0.85,
            evidence_count=3,
            last_evidence_type="PROVE_MODE",
            updated_at=now - timedelta(minutes=1),
        ),
        # No confidence recorded yet => calibration_gap=None, is_illusion=False
        LearnerConceptMastery(
            user_id=user_id,
            concept_key="distributed:consensus-raft",
            mastery_score=0.62,
            evidence_count=1,
            last_evidence_type="PROVE_MODE",
            updated_at=now - timedelta(minutes=2),
        ),
    ]
    memories = [
        LearnerMemoryItem(
            user_id=user_id,
            memory_key=f"prove_mode:milestone:{m1_id}",
            value={"confidence": 0.85, "score": 45},
            category=MemoryCategory.KNOWLEDGE,
            epistemic_level=MemoryEpistemicLevel.OBSERVED,
            confidence=0.9,
            sample_size=1,
            evidence=({"score": 45},),
            status=MemoryStatus.CONFIRMED,
        ),
        # Also test 1..5 Likert scale normalization (4.5 / 5 = 0.90)
        LearnerMemoryItem(
            user_id=user_id,
            memory_key=f"prove_mode:milestone:{m2_id}",
            value={"confidence_score": 4.5, "score": 85},
            category=MemoryCategory.KNOWLEDGE,
            epistemic_level=MemoryEpistemicLevel.OBSERVED,
            confidence=0.9,
            sample_size=1,
            evidence=({"score": 85},),
            status=MemoryStatus.CONFIRMED,
        ),
    ]

    bridge = _FakePlanningBridge(
        roadmaps_by_user={
            user_id: [
                RoadmapExecutionContextDTO(
                    roadmap_id=roadmap_id,
                    user_id=user_id,
                    title="Backend Systems",
                    status="ACTIVE",
                    target_date=None,
                    official_schedule_id=None,
                    weekly_reschedule_budget=3,
                    weekly_reschedule_used=0,
                    budget_week_start=None,
                )
            ]
        },
        milestones_by_roadmap={
            roadmap_id: {
                m1_id: MilestoneExecutionContextDTO(
                    milestone_id=m1_id,
                    roadmap_id=roadmap_id,
                    sequence_order=1,
                    title="Indexing & Query Plans",
                ),
                m2_id: MilestoneExecutionContextDTO(
                    milestone_id=m2_id,
                    roadmap_id=roadmap_id,
                    sequence_order=2,
                    title="ACID Transactions",
                ),
            },
            other_roadmap_id: {
                m3_id: MilestoneExecutionContextDTO(
                    milestone_id=m3_id,
                    roadmap_id=other_roadmap_id,
                    sequence_order=1,
                    title="Foreign Milestone",
                )
            },
        },
    )
    repo = _FakeLearnerMemoryRepo(
        memories_by_user={user_id: memories},
        masteries_by_user={user_id: masteries},
    )
    use_case = ListConceptMasteriesUseCase(
        repository=repo,
        planning_bridge=bridge,  # type: ignore[arg-type]
    )

    # Full list for learner
    res_all = await use_case.execute(user_id=user_id)
    assert res_all.total == 3
    assert res_all.illusion_of_competence_count == 1
    by_key = {item.concept_key: item for item in res_all.items}

    m1 = by_key[f"milestone:{m1_id}"]
    assert m1.concept_name == "Indexing & Query Plans"
    assert m1.mastery_score == 0.45
    assert m1.mastery_pct == 45.0
    assert m1.status == "NEEDS_REINFORCEMENT"
    assert m1.confidence_score == 0.85
    assert m1.calibration_gap == 40.0
    assert m1.is_illusion_of_competence is True

    m2 = by_key[f"milestone:{m2_id}"]
    assert m2.concept_name == "ACID Transactions"
    assert m2.status == "MASTERED"
    assert m2.confidence_score == 0.9
    assert m2.calibration_gap == 5.0
    assert m2.is_illusion_of_competence is False

    m3 = by_key["distributed:consensus-raft"]
    assert m3.status == "DEVELOPING"
    assert m3.confidence_score is None
    assert m3.calibration_gap is None
    assert m3.is_illusion_of_competence is False

    # Filtered by owned roadmap_id
    res_rm = await use_case.execute(user_id=user_id, roadmap_id=roadmap_id)
    assert res_rm.total == 2
    assert res_rm.illusion_of_competence_count == 1

    # Filtered by another user's roadmap_id (IDOR protection -> empty)
    res_idor = await use_case.execute(user_id=user_id, roadmap_id=other_roadmap_id)
    assert res_idor.total == 0
    assert res_idor.items == []
    assert res_idor.illusion_of_competence_count == 0


@pytest.mark.asyncio
async def test_concept_masteries_router_endpoint() -> None:
    user_id = uuid4()
    other_user_id = uuid4()
    repo = _FakeLearnerMemoryRepo(
        masteries_by_user={
            user_id: [
                LearnerConceptMastery(
                    user_id=user_id,
                    concept_key="python:async-io",
                    mastery_score=0.55,
                    evidence_count=2,
                    last_evidence_type="PROVE_MODE",
                )
            ],
            other_user_id: [
                LearnerConceptMastery(
                    user_id=other_user_id,
                    concept_key="secret:other-user",
                    mastery_score=0.95,
                    evidence_count=4,
                    last_evidence_type="PROVE_MODE",
                )
            ],
        },
        memories_by_user={
            user_id: [
                LearnerMemoryItem(
                    user_id=user_id,
                    memory_key="prove_mode:python:async-io",
                    value={"confidence": 0.9},
                    category=MemoryCategory.KNOWLEDGE,
                    epistemic_level=MemoryEpistemicLevel.OBSERVED,
                    confidence=0.9,
                    sample_size=1,
                    evidence=({},),
                    status=MemoryStatus.CONFIRMED,
                )
            ]
        },
    )
    uc = ListConceptMasteriesUseCase(repository=repo, planning_bridge=None)

    test_app = FastAPI()
    test_app.include_router(account_router)
    test_app.dependency_overrides[get_current_learner_id] = lambda: user_id
    test_app.dependency_overrides[get_list_concept_masteries_use_case] = lambda: uc

    async with httpx.AsyncClient(
        transport=ASGITransport(app=test_app), base_url="http://test"
    ) as client:
        resp = await client.get("/api/v1/account/concept-masteries")

    assert resp.status_code == 200
    payload = resp.json()
    assert payload["total"] == 1
    assert payload["illusion_of_competence_count"] == 1
    assert payload["items"][0]["concept_key"] == "python:async-io"
    assert payload["items"][0]["calibration_gap"] == 35.0
    assert payload["items"][0]["is_illusion_of_competence"] is True


# ---------------------------------------------------------------------------
# 3. Weekly Availability Snapshot tests (account/public_api.py)
# ---------------------------------------------------------------------------


@dataclass
class _FakeAvailabilityRow:
    id: UUID
    user_id: UUID
    mode: str
    daily_quotas: dict[str, Any]
    min_session_minutes: int = 30


@dataclass
class _FakeAvailabilitySlotRow:
    day_of_week: int
    start_time: time
    end_time: time
    slot_type: str
    energy_level: str = "MEDIUM"
    end_day_offset: int = 0
    is_active: bool = True


class _FakeScalarResult:
    def __init__(self, scalar_val: Any = None, list_vals: list[Any] | None = None) -> None:
        self._scalar_val = scalar_val
        self._list_vals = list_vals or []

    def scalar_one_or_none(self) -> Any:
        return self._scalar_val

    def scalars(self) -> _FakeScalarResult:
        return self

    def all(self) -> list[Any]:
        return list(self._list_vals)


class _FakeAsyncSession:
    """Minimal AsyncSession stub dispatching sequentially for UserORM, AvailabilityORM, SlotORM."""

    def __init__(self, responses: list[_FakeScalarResult]) -> None:
        self._responses = list(responses)

    async def execute(self, stmt: Any) -> _FakeScalarResult:
        del stmt
        if not self._responses:
            return _FakeScalarResult()
        return self._responses.pop(0)


class _FakeCalendarConnectionRepo:
    def __init__(self, connections: list[CalendarConnection]) -> None:
        self._connections = connections

    async def get_by_user_id(self, user_id: UUID) -> list[CalendarConnection]:
        return [c for c in self._connections if c.user_id == user_id]


class _FakeCalendarProvider:
    def __init__(
        self,
        intervals: list[CalendarTimeInterval] | None = None,
        *,
        should_fail: bool = False,
    ) -> None:
        self._intervals = intervals or []
        self._should_fail = should_fail
        self.calls: list[dict[str, Any]] = []

    async def get_free_busy_intervals(
        self,
        refresh_token: str,
        calendar_ids: list[str],
        time_min: datetime,
        time_max: datetime,
    ) -> list[CalendarTimeInterval]:
        self.calls.append(
            {
                "refresh_token": refresh_token,
                "calendar_ids": calendar_ids,
                "time_min": time_min,
                "time_max": time_max,
            }
        )
        if self._should_fail:
            raise CalendarProviderError("Upstream Google Calendar error")
        return list(self._intervals)


@pytest.mark.asyncio
async def test_weekly_availability_snapshot_mode_b_with_external_busy_blocks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user_id = uuid4()
    avail_id = uuid4()
    fernet_key = Fernet.generate_key().decode("utf-8")
    encrypted_token = encrypt_token("refresh-secret-123", key=fernet_key)

    from src.account.infrastructure.adapters import (
        weekly_availability_query_adapter as adapter_mod,
    )

    monkeypatch.setattr(
        adapter_mod,
        "get_settings",
        lambda: type("_S", (), {"calendar_encryption_key": fernet_key})(),
    )

    avail_row = _FakeAvailabilityRow(
        id=avail_id,
        user_id=user_id,
        mode="MODE_B",
        daily_quotas={
            "monday": {"enabled": True, "quota_hours": 2.0},
            "tuesday": {"enabled": False, "quota_hours": 2.0},
            "wednesday": {"enabled": True, "quota_hours": 3.0},
            "thursday": {"enabled": False, "quota_hours": 0.0},
            "friday": {"enabled": False, "quota_hours": 0.0},
            "saturday": {"enabled": False, "quota_hours": 0.0},
            "sunday": {"enabled": False, "quota_hours": 0.0},
        },
    )
    slot_rows = [
        _FakeAvailabilitySlotRow(
            day_of_week=0,
            start_time=time(19, 0),
            end_time=time(21, 0),
            slot_type="FIXED",
            energy_level="HIGH",
        ),
        _FakeAvailabilitySlotRow(
            day_of_week=1,
            start_time=time(9, 0),
            end_time=time(11, 0),
            slot_type="FIXED",
            energy_level="LOW",
            is_active=False,
        ),
        _FakeAvailabilitySlotRow(
            day_of_week=2,
            start_time=time(8, 0),
            end_time=time(10, 30),
            slot_type="FIXED",
            energy_level="MEDIUM",
        ),
    ]
    fake_session = _FakeAsyncSession(
        [
            _FakeScalarResult(scalar_val="Asia/Ho_Chi_Minh"),  # UserORM.timezone
            _FakeScalarResult(scalar_val=avail_row),  # AvailabilityORM
            _FakeScalarResult(list_vals=slot_rows),  # AvailabilitySlotORM
        ]
    )
    conn = CalendarConnection(
        user_id=user_id,
        provider="GOOGLE",
        external_calendar_id="focusflow@group.calendar.google.com",
        oauth_refresh_token_encrypted=encrypted_token,
        sync_status="ACTIVE",
        source_calendars_json=[
            "primary",
            "work@group.calendar.google.com",
            "focusflow@group.calendar.google.com",
        ],
    )
    busy_1 = CalendarTimeInterval(
        start_time=datetime(2026, 5, 11, 13, 0, tzinfo=UTC),
        end_time=datetime(2026, 5, 11, 14, 0, tzinfo=UTC),
    )
    provider = _FakeCalendarProvider(intervals=[busy_1])

    adapter = SqlAlchemyWeeklyAvailabilityQueryAdapter(
        session=fake_session,  # type: ignore[arg-type]
        calendar_repo=_FakeCalendarConnectionRepo([conn]),  # type: ignore[arg-type]
        calendar_provider=provider,  # type: ignore[arg-type]
    )
    snapshot = await adapter.get_weekly_availability_snapshot(
        user_id=user_id,
        week_start=date(2026, 5, 11),
        week_end=date(2026, 5, 17),
    )

    assert isinstance(snapshot, WeeklyAvailabilitySnapshotDTO)
    assert snapshot.availability_mode == "MODE_B"
    assert snapshot.daily_capacity_minutes == 150
    assert snapshot.daily_capacity_by_day["monday"] == 120
    assert snapshot.daily_capacity_by_day["tuesday"] == 0
    assert snapshot.daily_capacity_by_day["wednesday"] == 150
    assert len(snapshot.windows) == 2
    assert snapshot.windows[0] == WeeklyAvailabilityWindowDTO(
        day_of_week=0,
        day_name="monday",
        start_time=time(19, 0),
        end_time=time(21, 0),
        energy_level="HIGH",
        end_day_offset=0,
        slot_type="FIXED",
    )
    assert snapshot.external_busy_blocks == (
        ExternalCalendarBusyBlockDTO(
            start_at=busy_1.start_time,
            end_at=busy_1.end_time,
            summary="Lịch bận",
            source="GOOGLE_CALENDAR",
        ),
    )
    assert len(provider.calls) == 1
    assert provider.calls[0]["refresh_token"] == "refresh-secret-123"
    assert provider.calls[0]["calendar_ids"] == ["primary", "work@group.calendar.google.com"]


@pytest.mark.asyncio
async def test_weekly_availability_snapshot_unconfigured_and_no_calendar_never_fails() -> None:
    user_id = uuid4()
    fake_session = _FakeAsyncSession(
        [
            _FakeScalarResult(scalar_val="UTC"),  # UserORM.timezone
            _FakeScalarResult(scalar_val=None),  # No AvailabilityORM
        ]
    )
    adapter = SqlAlchemyWeeklyAvailabilityQueryAdapter(
        session=fake_session,  # type: ignore[arg-type]
        calendar_repo=_FakeCalendarConnectionRepo([]),  # type: ignore[arg-type]
        calendar_provider=None,
    )
    snapshot = await adapter.get_weekly_availability_snapshot(
        user_id=user_id,
        week_start=date(2026, 5, 11),
        week_end=date(2026, 5, 17),
    )
    assert snapshot.availability_mode is None
    assert snapshot.daily_capacity_minutes is None
    assert snapshot.windows == ()
    assert snapshot.external_busy_blocks == ()


@pytest.mark.asyncio
async def test_weekly_availability_snapshot_mode_a_and_provider_error_graceful_degradation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user_id = uuid4()
    avail_id = uuid4()
    fernet_key = Fernet.generate_key().decode("utf-8")
    encrypted_token = encrypt_token("refresh-secret-err", key=fernet_key)

    from src.account.infrastructure.adapters import (
        weekly_availability_query_adapter as adapter_mod,
    )

    monkeypatch.setattr(
        adapter_mod,
        "get_settings",
        lambda: type("_S", (), {"calendar_encryption_key": fernet_key})(),
    )

    avail_row = _FakeAvailabilityRow(
        id=avail_id,
        user_id=user_id,
        mode="MODE_A",
        daily_quotas={
            "monday": {
                "enabled": True,
                "quota_hours": 2.5,
                "allowed_window": {"start": "08:00", "end": "22:00"},
            },
            "tuesday": {"enabled": False, "quota_hours": 0.0},
            "wednesday": {"enabled": False, "quota_hours": 0.0},
            "thursday": {"enabled": False, "quota_hours": 0.0},
            "friday": {"enabled": False, "quota_hours": 0.0},
            "saturday": {"enabled": False, "quota_hours": 0.0},
            "sunday": {"enabled": False, "quota_hours": 0.0},
        },
    )
    fake_session = _FakeAsyncSession(
        [
            _FakeScalarResult(scalar_val="Asia/Ho_Chi_Minh"),
            _FakeScalarResult(scalar_val=avail_row),
            _FakeScalarResult(list_vals=[]),  # Fallback to daily_quotas allowed_window
        ]
    )
    conn = CalendarConnection(
        user_id=user_id,
        provider="GOOGLE",
        external_calendar_id="primary",
        oauth_refresh_token_encrypted=encrypted_token,
        sync_status="ACTIVE",
    )
    failing_provider = _FakeCalendarProvider(should_fail=True)

    adapter = SqlAlchemyWeeklyAvailabilityQueryAdapter(
        session=fake_session,  # type: ignore[arg-type]
        calendar_repo=_FakeCalendarConnectionRepo([conn]),  # type: ignore[arg-type]
        calendar_provider=failing_provider,  # type: ignore[arg-type]
    )
    snapshot = await adapter.get_weekly_availability_snapshot(
        user_id=user_id,
        week_start=date(2026, 5, 11),
        week_end=date(2026, 5, 17),
    )
    assert snapshot.availability_mode == "MODE_A"
    assert snapshot.daily_capacity_minutes == 150
    assert snapshot.daily_capacity_by_day["monday"] == 150
    assert len(snapshot.windows) == 1
    assert snapshot.windows[0].start_time == time(8, 0)
    assert snapshot.windows[0].end_time == time(22, 0)
    assert snapshot.windows[0].slot_type == "ALLOWED"
    # Provider failure degrades cleanly to empty busy blocks
    assert snapshot.external_busy_blocks == ()


@pytest.mark.asyncio
async def test_public_api_get_weekly_availability_snapshot_helper() -> None:
    user_id = uuid4()
    fake_session = _FakeAsyncSession(
        [
            _FakeScalarResult(scalar_val="Asia/Ho_Chi_Minh"),  # UserORM.timezone
            _FakeScalarResult(list_vals=[]),  # CalendarConnectionORM
            _FakeScalarResult(scalar_val=None),  # AvailabilityORM
        ]
    )
    snapshot = await get_weekly_availability_snapshot(
        fake_session,
        user_id,
        date(2026, 5, 11),
        date(2026, 5, 17),
    )
    assert snapshot.user_id == user_id
    assert snapshot.availability_mode is None
    assert snapshot.windows == ()
    assert snapshot.external_busy_blocks == ()
