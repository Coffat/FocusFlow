from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

import pytest
from uuid6 import uuid7

from src.execution.public_api import ExistingScheduledTaskDTO
from src.planning.application.services.learning_quality import validate_task_coverage
from src.planning.application.services.milestone_scoped_decomposer import (
    MilestoneOutcomeBatch,
    _validate_batch_coverage,
)
from src.planning.application.services.preliminary_feasibility_service import (
    _apply_preliminary_result_to_roadmap,
    _verify_preliminary_hash_matches,
    resolve_effective_milestones_for_proposal,
)
from src.planning.application.use_cases.milestone_use_cases import ApproveMilestonesUseCase
from src.planning.domain.models.milestone import Milestone, MilestoneStatus
from src.planning.domain.models.roadmap import Roadmap, RoadmapStatus
from src.planning.domain.services.milestone_effort_allocator import MilestoneEffortAllocator
from src.planning.domain.services.spatio_temporal_engine import SpatioTemporalRuleEngine
from src.planning.domain.services.validation_types import (
    AvailabilityConfigurationDTO,
    AvailabilitySlotDTO,
)


class _FakeUnitOfWork:
    def __init__(self) -> None:
        self.committed = False

    async def __aenter__(self) -> _FakeUnitOfWork:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def commit(self) -> None:
        self.committed = True

    async def rollback(self) -> None:
        return None


class _FakeRoadmapRepo:
    def __init__(self, roadmap: Roadmap) -> None:
        self.roadmap = roadmap

    async def get_by_id_for_user(
        self,
        roadmap_id: UUID,
        user_id: UUID,
        *,
        for_update: bool = False,
    ) -> Roadmap | None:
        _ = for_update
        if self.roadmap.id == roadmap_id and self.roadmap.user_id == user_id:
            return self.roadmap
        return None

    async def save(self, roadmap: Roadmap) -> Roadmap:
        self.roadmap = roadmap
        return roadmap


class _FakeMilestoneRepo:
    def __init__(self, milestones: list[Milestone]) -> None:
        self.milestones = list(milestones)
        self.saved: list[Milestone] = []

    async def list_by_roadmap_id(self, roadmap_id: UUID) -> list[Milestone]:
        return [m for m in self.milestones if m.roadmap_id == roadmap_id]

    async def save_many(self, roadmap_id: UUID, milestones: Sequence[Milestone]) -> list[Milestone]:
        _ = roadmap_id
        self.milestones = list(milestones)
        self.saved = list(milestones)
        return list(milestones)


def test_calculate_available_capacity_mode_b_daytime_busy_preserves_evening_slot() -> None:
    monday = date(2026, 11, 2)
    avail = AvailabilityConfigurationDTO(
        mode="MODE_B",
        default_daily_quota_minutes=120,
        daily_quota_minutes={"monday": 120},
        availability_slots=(
            AvailabilitySlotDTO(
                day_of_week="monday",
                start_time="19:00",
                end_time="21:00",
                end_day_offset=0,
                is_active=True,
            ),
        ),
        disabled_weekdays=frozenset(),
        timezone="Asia/Ho_Chi_Minh",
    )
    daytime_external_dict = [
        {
            "status": "TODO",
            "title": "Work Shift",
            "scheduled_date": monday.isoformat(),
            "scheduled_start": f"{monday.isoformat()}T09:00:00+07:00",
            "scheduled_end": f"{monday.isoformat()}T17:00:00+07:00",
            "estimated_minutes": 480,
        }
    ]
    daytime_gcal_dto = [
        ExistingScheduledTaskDTO(
            task_id=uuid7(),
            roadmap_id=UUID(int=0),
            milestone_id=UUID(int=0),
            title="Google Calendar Busy",
            scheduled_date=monday,
            scheduled_start=datetime.fromisoformat(f"{monday.isoformat()}T09:00:00+07:00"),
            scheduled_end=datetime.fromisoformat(f"{monday.isoformat()}T17:00:00+07:00"),
            estimated_minutes=480,
            status="TODO",
        )
    ]

    for ext in (daytime_external_dict, daytime_gcal_dto):
        avail_mins = SpatioTemporalRuleEngine.calculate_available_capacity_minutes(
            avail,
            start_date=monday,
            target_date=monday,
            existing_tasks=ext,
        )
        hard_mins, _ = SpatioTemporalRuleEngine.calculate_hard_packable_capacity(
            avail,
            start_date=monday,
            target_date=monday,
            existing_tasks=ext,
            min_unit_minutes=1,
        )
        assert avail_mins == 120
        assert avail_mins == hard_mins


def test_calculate_available_capacity_mode_b_gcal_allowed_window_with_daytime_busy() -> None:
    monday = date(2026, 11, 2)
    avail = AvailabilityConfigurationDTO(
        mode="MODE_B",
        default_daily_quota_minutes=960,
        daily_quota_minutes={"monday": 960},
        availability_slots=(
            AvailabilitySlotDTO(
                day_of_week="monday",
                start_time="07:00",
                end_time="23:00",
                end_day_offset=0,
                is_active=True,
            ),
        ),
        disabled_weekdays=frozenset(),
        timezone="Asia/Ho_Chi_Minh",
    )
    gcal_busy = [
        ExistingScheduledTaskDTO(
            task_id=uuid7(),
            roadmap_id=UUID(int=0),
            milestone_id=UUID(int=0),
            title="Google Calendar Busy",
            scheduled_date=monday,
            scheduled_start=datetime.fromisoformat(f"{monday.isoformat()}T09:00:00+07:00"),
            scheduled_end=datetime.fromisoformat(f"{monday.isoformat()}T17:00:00+07:00"),
            estimated_minutes=480,
            status="TODO",
        )
    ]

    assert (
        SpatioTemporalRuleEngine.calculate_available_capacity_minutes(
            avail,
            start_date=monday,
            target_date=monday,
            existing_tasks=gcal_busy,
        )
        == 480
    )
    assert (
        SpatioTemporalRuleEngine.calculate_available_capacity_minutes(
            avail,
            start_date=monday,
            target_date=monday,
            existing_tasks=gcal_busy,
            daily_workload_cap_minutes=180,
        )
        == 180
    )


def test_calculate_available_capacity_deducts_untimed_and_overlapping_tasks() -> None:
    monday = date(2026, 11, 2)
    avail_a = AvailabilityConfigurationDTO(
        mode="MODE_A",
        default_daily_quota_minutes=120,
        daily_quota_minutes={"monday": 120},
        availability_slots=(),
        disabled_weekdays=frozenset(),
        timezone="Asia/Ho_Chi_Minh",
    )
    untimed = [
        {
            "status": "TODO",
            "scheduled_date": monday.isoformat(),
            "estimated_minutes": 45,
        }
    ]
    assert (
        SpatioTemporalRuleEngine.calculate_available_capacity_minutes(
            avail_a,
            start_date=monday,
            target_date=monday,
            existing_tasks=untimed,
        )
        == 75
    )

    avail_b = AvailabilityConfigurationDTO(
        mode="MODE_B",
        default_daily_quota_minutes=120,
        daily_quota_minutes={"monday": 120},
        availability_slots=(
            AvailabilitySlotDTO(
                day_of_week="monday",
                start_time="19:00",
                end_time="21:00",
                end_day_offset=0,
                is_active=True,
            ),
        ),
        disabled_weekdays=frozenset(),
        timezone="Asia/Ho_Chi_Minh",
    )
    assert (
        SpatioTemporalRuleEngine.calculate_available_capacity_minutes(
            avail_b,
            start_date=monday,
            target_date=monday,
            existing_tasks=untimed,
        )
        == 75
    )

    overlapping = [
        {
            "status": "TODO",
            "scheduled_date": monday.isoformat(),
            "scheduled_start": f"{monday.isoformat()}T19:00:00+07:00",
            "scheduled_end": f"{monday.isoformat()}T20:00:00+07:00",
            "estimated_minutes": 60,
        }
    ]
    assert (
        SpatioTemporalRuleEngine.calculate_available_capacity_minutes(
            avail_b,
            start_date=monday,
            target_date=monday,
            existing_tasks=overlapping,
            daily_workload_cap_minutes=90,
        )
        == 30
    )


@pytest.mark.asyncio
async def test_approve_milestones_fit_capacity_persists_shortened_planned_effort() -> None:
    now = datetime(2026, 11, 2, 10, 0, tzinfo=UTC)
    user_id = uuid7()
    roadmap_id = uuid7()
    milestones = [
        Milestone(
            id=uuid7(),
            roadmap_id=roadmap_id,
            sequence_order=1,
            title="Cột mốc 1: Nền tảng",
            learning_outcomes=("Hiểu khái niệm cốt lõi",),
            completion_criteria="Bài tập thực hành",
            estimated_effort_minutes=300,
            required_concepts=("core",),
            status=MilestoneStatus.PENDING,
            created_at=now,
            updated_at=now,
        ),
        Milestone(
            id=uuid7(),
            roadmap_id=roadmap_id,
            sequence_order=2,
            title="Cột mốc 2: Thực hành",
            learning_outcomes=("Xây dựng API cơ bản",),
            completion_criteria="Mini project",
            estimated_effort_minutes=300,
            required_concepts=("api",),
            status=MilestoneStatus.PENDING,
            created_at=now,
            updated_at=now,
        ),
        Milestone(
            id=uuid7(),
            roadmap_id=roadmap_id,
            sequence_order=3,
            title="Cột mốc 3: Nâng cao",
            learning_outcomes=("Tối ưu hiệu năng",),
            completion_criteria="Đồ án cuối khóa",
            estimated_effort_minutes=360,
            required_concepts=("perf",),
            status=MilestoneStatus.PENDING,
            created_at=now,
            updated_at=now,
        ),
    ]

    kept_scope = [
        {
            "sequence_order": 1,
            "milestone_id": str(milestones[0].id),
            "title": milestones[0].title,
            "completion_criteria": milestones[0].completion_criteria,
            "estimated_effort_minutes": 300,
            "minimum_defensible_effort_minutes": 150,
            "normalized_planned_effort_minutes": 180,
            "planned_effort_minutes": 180,
            "expected_outcomes": ["M1-O1: Hiểu khái niệm cốt lõi"],
            "dependencies": [],
            "prerequisite_milestone_ids": [],
        },
        {
            "sequence_order": 2,
            "milestone_id": str(milestones[1].id),
            "title": milestones[1].title,
            "completion_criteria": milestones[1].completion_criteria,
            "estimated_effort_minutes": 300,
            "minimum_defensible_effort_minutes": 150,
            "normalized_planned_effort_minutes": 150,
            "planned_effort_minutes": 150,
            "expected_outcomes": ["M2-O1: Xây dựng API cơ bản"],
            "dependencies": [1],
            "prerequisite_milestone_ids": [],
        },
    ]
    deferred_scope = [
        {
            "sequence_order": 3,
            "milestone_id": str(milestones[2].id),
            "title": milestones[2].title,
            "completion_criteria": milestones[2].completion_criteria,
            "estimated_effort_minutes": 360,
            "minimum_defensible_effort_minutes": 210,
            "learning_outcomes": ["M3-O1: Tối ưu hiệu năng"],
            "dependencies": [2],
            "prerequisite_milestone_ids": [],
        }
    ]
    proposal_hash = MilestoneEffortAllocator._compute_proposal_hash(
        version=1,
        status="FIT_CAPACITY_REQUIRES_APPROVAL",
        kept_scope=kept_scope,
        deferred_scope=deferred_scope,
        hard_packable_capacity_minutes=360,
        target_date=date(2026, 11, 16),
    )
    prelim_payload: dict[str, Any] = {
        "status": "FIT_CAPACITY_REQUIRES_APPROVAL",
        "scope_proposal_version": 1,
        "scope_proposal_hash": proposal_hash,
        "requires_learner_approval": True,
        "scope_approval_status": "PENDING_LEARNER_APPROVAL",
        "approved_scope_version": None,
        "hard_packable_capacity_minutes": 360,
        "target_date": "2026-11-16",
        "kept_scope": kept_scope,
        "deferred_scope": deferred_scope,
    }

    roadmap = Roadmap(
        id=roadmap_id,
        user_id=user_id,
        goal_id=uuid7(),
        title="Roadmap FIT_CAPACITY",
        status=RoadmapStatus.INITIALIZED,
        start_date=date(2026, 11, 2),
        target_date=date(2026, 11, 16),
        planning_metadata={},
        created_at=now,
        updated_at=now,
    )
    _apply_preliminary_result_to_roadmap(roadmap, prelim_payload, milestones=milestones, now=now)

    stored_prelim = roadmap.planning_metadata["preliminary_feasibility"]
    assert isinstance(stored_prelim, dict)
    assert stored_prelim["kept_effort_by_order"] == {"1": 180, "2": 150}
    assert all(
        item["planned_effort_minutes"] == item["normalized_planned_effort_minutes"]
        for item in stored_prelim["kept_scope"]
    )
    assert _verify_preliminary_hash_matches(
        stored_prelim,
        version=1,
        status="FIT_CAPACITY_REQUIRES_APPROVAL",
        kept_scope_items=stored_prelim["kept_scope"],
        deferred_scope_items=stored_prelim["deferred_scope"],
    )

    roadmap_repo = _FakeRoadmapRepo(roadmap)
    milestone_repo = _FakeMilestoneRepo(milestones)
    uow = _FakeUnitOfWork()
    uc = ApproveMilestonesUseCase(
        roadmap_repo=roadmap_repo,  # type: ignore[arg-type]
        milestone_repo=milestone_repo,  # type: ignore[arg-type]
        uow=uow,  # type: ignore[arg-type]
    )

    approved = await uc.execute(
        user_id=user_id,
        roadmap_id=roadmap_id,
        accept_fit_capacity=True,
        confirmed_scope_proposal_version=1,
        now=now,
    )

    by_seq = {m.sequence_order: m for m in approved}
    assert by_seq[1].status == MilestoneStatus.APPROVED
    assert by_seq[1].estimated_effort_minutes == 180
    assert by_seq[2].status == MilestoneStatus.APPROVED
    assert by_seq[2].estimated_effort_minutes == 150
    assert by_seq[3].status == MilestoneStatus.PENDING
    assert by_seq[3].estimated_effort_minutes == 360
    assert uow.committed is True

    # Even if an already-approved milestone still holds a stale larger effort,
    # resolve_effective_milestones_for_proposal guarantees Step 4 gets planned_effort_minutes.
    stale_m1 = Milestone(
        id=milestones[0].id,
        roadmap_id=roadmap_id,
        sequence_order=1,
        title=milestones[0].title,
        learning_outcomes=milestones[0].learning_outcomes,
        completion_criteria=milestones[0].completion_criteria,
        estimated_effort_minutes=300,
        required_concepts=milestones[0].required_concepts,
        status=MilestoneStatus.APPROVED,
        created_at=now,
        updated_at=now,
    )
    stale_m2 = Milestone(
        id=milestones[1].id,
        roadmap_id=roadmap_id,
        sequence_order=2,
        title=milestones[1].title,
        learning_outcomes=milestones[1].learning_outcomes,
        completion_criteria=milestones[1].completion_criteria,
        estimated_effort_minutes=300,
        required_concepts=milestones[1].required_concepts,
        status=MilestoneStatus.APPROVED,
        created_at=now,
        updated_at=now,
    )
    resolved = resolve_effective_milestones_for_proposal(
        roadmap_repo.roadmap,
        [stale_m1, stale_m2, by_seq[3]],
    )
    assert [(m.sequence_order, m.estimated_effort_minutes) for m in resolved] == [
        (1, 180),
        (2, 150),
    ]


def test_strict_fit_capacity_tightens_batch_and_milestone_effort_ceiling() -> None:
    now = datetime(2026, 11, 2, 10, 0, tzinfo=UTC)
    milestone = Milestone(
        id=uuid7(),
        roadmap_id=uuid7(),
        sequence_order=1,
        title="SQL Cơ bản",
        learning_outcomes=("Viết câu truy vấn SELECT",),
        completion_criteria="Hoàn thành 5 bài tập",
        estimated_effort_minutes=200,
        required_concepts=("sql",),
        status=MilestoneStatus.APPROVED,
        created_at=now,
        updated_at=now,
    )
    batch = MilestoneOutcomeBatch(
        batch_index=1,
        batch_total=1,
        outcome_indices=(0,),
        outcomes=("Viết câu truy vấn SELECT",),
        outcome_ids=("M1-O1",),
        effort_minutes=200,
        min_tasks=2,
        max_tasks=4,
    )

    def _make_tasks(total_minutes: int) -> list[dict[str, Any]]:
        half = total_minutes // 2
        return [
            {
                "task_id": "t1",
                "milestone_id": str(milestone.id),
                "title": "Học cú pháp SELECT",
                "estimated_minutes": half,
                "learning_objective": "Nắm vững SELECT và WHERE",
                "completion_criteria": "Chạy đúng 3 truy vấn mẫu",
                "covered_outcome_ids": ["M1-O1"],
                "concept_ids": ["sql"],
            },
            {
                "task_id": "t2",
                "milestone_id": str(milestone.id),
                "title": "Luyện tập JOIN và GROUP BY",
                "estimated_minutes": total_minutes - half,
                "learning_objective": "Kết hợp bảng và gom nhóm",
                "completion_criteria": "Hoàn thành 2 bài tập tổng hợp",
                "covered_outcome_ids": ["M1-O1"],
                "concept_ids": ["sql"],
            },
        ]

    # Default non-FIT_CAPACITY allows up to 200% (400m)
    assert _validate_batch_coverage(_make_tasks(360), milestone=milestone, batch=batch) == []
    assert validate_task_coverage(_make_tasks(360), [milestone], strict_fit_capacity=False) == []

    # strict_fit_capacity=True caps at max(200 * 1.15=230, 200 + 30=230) = 230m
    assert (
        _validate_batch_coverage(
            _make_tasks(230),
            milestone=milestone,
            batch=batch,
            strict_fit_capacity=True,
        )
        == []
    )
    strict_batch_violations = _validate_batch_coverage(
        _make_tasks(240),
        milestone=milestone,
        batch=batch,
        strict_fit_capacity=True,
    )
    assert any(v.rule_code == "MILESTONE_TASK_EFFORT_MISMATCH" for v in strict_batch_violations)

    assert validate_task_coverage(_make_tasks(230), [milestone], strict_fit_capacity=True) == []
    strict_task_violations = validate_task_coverage(
        _make_tasks(240), [milestone], strict_fit_capacity=True
    )
    assert any(v.rule_code == "MILESTONE_TASK_EFFORT_MISMATCH" for v in strict_task_violations)

    # Smaller batch (120m): max(120 * 1.15=138, 120 + 30=150) = 150m
    small_batch = MilestoneOutcomeBatch(
        batch_index=1,
        batch_total=1,
        outcome_indices=(0,),
        outcomes=("Viết câu truy vấn SELECT",),
        outcome_ids=("M1-O1",),
        effort_minutes=120,
        min_tasks=2,
        max_tasks=3,
    )
    assert (
        _validate_batch_coverage(
            _make_tasks(150),
            milestone=milestone,
            batch=small_batch,
            strict_fit_capacity=True,
        )
        == []
    )
    small_violations = _validate_batch_coverage(
        _make_tasks(160),
        milestone=milestone,
        batch=small_batch,
        strict_fit_capacity=True,
    )
    assert any(v.rule_code == "MILESTONE_TASK_EFFORT_MISMATCH" for v in small_violations)


def test_calculate_hard_packable_capacity_excludes_sub_unit_daily_remnants() -> None:
    """Days whose remaining daily quota is below min_unit_minutes (e.g. 15m < 30m) cannot host a study block."""
    availability = AvailabilityConfigurationDTO(
        mode="MODE_A",
        daily_quota_minutes={
            "monday": 180,
            "tuesday": 180,
            "wednesday": 180,
            "thursday": 180,
            "friday": 180,
            "saturday": 180,
            "sunday": 180,
        },
    )
    existing_tasks = [
        {"scheduled_date": "2026-11-30", "estimated_minutes": 165, "status": "TODO"},
        {"scheduled_date": "2026-12-01", "estimated_minutes": 155, "status": "TODO"},
        {"scheduled_date": "2026-12-02", "estimated_minutes": 140, "status": "TODO"},
    ]

    p_hard, dmap = SpatioTemporalRuleEngine.calculate_hard_packable_capacity(
        availability,
        start_date=date(2026, 11, 30),
        target_date=date(2026, 12, 2),
        existing_tasks=existing_tasks,
    )

    assert dmap[date(2026, 11, 30)] == 0
    assert dmap[date(2026, 12, 1)] == 0
    assert dmap[date(2026, 12, 2)] == 40
    assert p_hard == 40
