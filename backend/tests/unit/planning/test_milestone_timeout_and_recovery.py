"""Unit tests for Phase 5: AI Generation Timeout & Checkpoint Recovery (AI_GATEWAY_TIMEOUT)."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Sequence
from datetime import UTC, date, datetime
from types import TracebackType
from typing import Any
from unittest.mock import patch
from uuid import UUID, uuid4

import pytest

from src.account.public_api import LearnerProfileDTO, UserSnapshotDTO
from src.planning.application.ports.milestone_checkpoint_port import (
    InMemoryMilestoneCheckpointStore,
    RedisMilestoneCheckpointStore,
)
from src.planning.application.services.milestone_scoped_decomposer import (
    MilestoneDecompositionTimeoutError,
    MilestoneScopedTaskDecomposer,
    calculate_dynamic_subjob_concurrency,
)
from src.planning.application.use_cases.proposal_generation_use_cases import (
    ExecuteScheduleProposalGenerationUseCase,
    InitiateScheduleProposalGenerationUseCase,
)
from src.planning.domain.models.goal import Goal
from src.planning.domain.models.knowledge_concept import (
    LearningResource,
    compute_deterministic_resource_id,
)
from src.planning.domain.models.milestone import Milestone, MilestoneStatus
from src.planning.domain.models.roadmap import Roadmap, RoadmapStatus
from src.planning.domain.models.schedule import ScheduleProposal, ScheduleProposalStatus
from src.planning.domain.services.validation_types import AvailabilityConfigurationDTO
from src.shared_kernel.application.llm_port import (
    LLMGenerationResult,
    LLMToolDeclarationDTO,
    LLMToolExecutor,
)
from src.shared_kernel.config import get_settings
from src.shared_kernel.domain.base import generate_uuid7
from src.shared_kernel.infrastructure.sse.job_store import InMemorySseJobStore

# ---------------------------------------------------------------------------
# Minimal deterministic fakes for Planning Use Cases
# ---------------------------------------------------------------------------


class _FakeUoW:
    def __init__(self) -> None:
        self.commits = 0
        self.rollbacks = 0

    async def __aenter__(self) -> _FakeUoW:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if exc_type is not None:
            self.rollbacks += 1

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        self.rollbacks += 1


class _FakeGoalRepo:
    def __init__(self, goal: Goal) -> None:
        self._goal = goal

    async def get_by_id(self, goal_id: UUID) -> Goal | None:
        return self._goal if self._goal.id == goal_id else None

    async def get_by_id_for_user(self, goal_id: UUID, user_id: UUID) -> Goal | None:
        if self._goal.id == goal_id and self._goal.user_id == user_id:
            return self._goal
        return None


class _FakeRoadmapRepo:
    def __init__(self, roadmap: Roadmap) -> None:
        self._roadmap = roadmap

    async def get_by_id_for_user(self, roadmap_id: UUID, user_id: UUID) -> Roadmap | None:
        if self._roadmap.id == roadmap_id and self._roadmap.user_id == user_id:
            return self._roadmap
        return None

    async def list_by_user_id(self, user_id: UUID, status: str | None = None) -> list[Roadmap]:
        if self._roadmap.user_id != user_id:
            return []
        if status is not None and self._roadmap.status.value != status:
            return []
        return [self._roadmap]

    async def save(self, roadmap: Roadmap) -> Roadmap:
        self._roadmap = roadmap
        return roadmap


class _FakeMilestoneRepo:
    def __init__(self, milestones: list[Milestone]) -> None:
        self._milestones = list(milestones)

    async def list_by_roadmap_id(self, roadmap_id: UUID) -> list[Milestone]:
        return [m for m in self._milestones if m.roadmap_id == roadmap_id]


class _FakeProposalRepo:
    def __init__(self) -> None:
        self.saved: list[ScheduleProposal] = []
        self.discarded_calls = 0

    async def discard_existing_drafts(self, roadmap_id: UUID, now: datetime) -> int:
        self.discarded_calls += 1
        return 0

    async def save(self, proposal: ScheduleProposal) -> ScheduleProposal:
        self.saved.append(proposal)
        return proposal

    async def get_latest_for_roadmap(self, roadmap_id: UUID) -> ScheduleProposal | None:
        return self.saved[-1] if self.saved else None


class _FakeAvailabilityPort:
    def __init__(self, config: AvailabilityConfigurationDTO) -> None:
        self._config = config

    async def get_availability_config(self, user_id: UUID) -> AvailabilityConfigurationDTO:
        return self._config


class _FakeLearnerProfilePort:
    def __init__(self, user_id: UUID) -> None:
        self._user_id = user_id

    async def get_learner_profile(self, user_id: UUID) -> LearnerProfileDTO:
        return LearnerProfileDTO(
            user_id=user_id,
            opt_session_minutes=60,
            estimation_bias_beta=1.0,
            peak_productivity_slots={},
        )


class _FakeUserQueryPort:
    def __init__(self, user_id: UUID, timezone: str = "UTC") -> None:
        self._user_id = user_id
        self._timezone = timezone

    async def get_user_by_id(self, user_id: UUID) -> UserSnapshotDTO | None:
        if user_id != self._user_id:
            return None
        return UserSnapshotDTO(
            id=user_id,
            email="learner@focusflow.dev",
            full_name="Test Learner",
            role="LEARNER",
            tier="FREE",
            is_locked=False,
            timezone=self._timezone,
        )


class _FakeExecSyncPort:
    async def get_tasks_for_roadmaps(
        self,
        roadmap_ids: Sequence[UUID],
        *,
        roadmap_target_dates: dict[UUID, date | None] | None = None,
    ) -> list[dict[str, Any]]:
        return []


class _RecordingQuotaFacade:
    def __init__(self) -> None:
        self.reserved: list[tuple[UUID, str]] = []
        self.committed: list[tuple[UUID, int, int, str]] = []
        self.released: list[tuple[UUID, str]] = []

    async def reserve_quota(
        self,
        user_id: UUID,
        operation_type: str = "ROADMAP_GEN",
        cost: int = 1,
        ttl_seconds: int = 120,
    ) -> UUID:
        res_id = generate_uuid7()
        self.reserved.append((res_id, operation_type))
        return res_id

    async def commit_reservation(
        self,
        reservation_id: UUID,
        *,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        model_name: str = "stub",
    ) -> None:
        self.committed.append((reservation_id, prompt_tokens, completion_tokens, model_name))

    async def release_reservation(self, reservation_id: UUID, *, reason: str = "") -> None:
        self.released.append((reservation_id, reason))


class _FakeKnowledgeBasePort:
    def __init__(self, resources: list[LearningResource] | None = None) -> None:
        self._resources = resources or []

    async def get_learning_resources_and_guidance(
        self,
        *,
        query: str | None = None,
        concept_ids: list[str] | None = None,
        limit: int = 6,
    ) -> list[LearningResource]:
        return list(self._resources[:limit])


def _make_four_milestone_fixture() -> tuple[
    UUID, Goal, Roadmap, list[Milestone], AvailabilityConfigurationDTO
]:
    now = datetime(2026, 6, 1, 8, 0, tzinfo=UTC)
    user_id = uuid4()
    goal_id = uuid4()
    roadmap_id = uuid4()

    goal = Goal(
        id=goal_id,
        user_id=user_id,
        title="Master Distributed Systems with Python",
        raw_description="Build resilient async backends with PostgreSQL and Redis.",
        target_date=date(2026, 9, 1),
        prior_knowledge_level="INTERMEDIATE",
        clarification_context=None,
        created_at=now,
        updated_at=now,
    )
    roadmap = Roadmap(
        id=roadmap_id,
        goal_id=goal_id,
        user_id=user_id,
        title="Distributed Python Roadmap",
        description="4-milestone learning path",
        start_date=date(2026, 6, 2),
        target_date=date(2026, 9, 1),
        status=RoadmapStatus.INITIALIZED,
        created_at=now,
        updated_at=now,
    )

    milestones: list[Milestone] = []
    for seq in range(1, 5):
        milestones.append(
            Milestone(
                id=uuid4(),
                roadmap_id=roadmap_id,
                title=f"Milestone {seq}: Core Module {seq}",
                description=f"Deep dive into module {seq}",
                sequence_order=seq,
                learning_outcomes=(f"M{seq}-O1: Master topic {seq}",),
                completion_criteria=f"Complete project {seq}",
                estimated_effort_minutes=120,
                required_concepts=(f"concept-{seq}",),
                unverified_concepts=(),
                status=MilestoneStatus.APPROVED,
                created_at=now,
                updated_at=now,
            )
        )

    avail = AvailabilityConfigurationDTO(
        mode="MODE_A",
        default_daily_quota_minutes=120,
        disabled_weekdays=(),
    )
    return user_id, goal, roadmap, milestones, avail


def _make_valid_milestone_payload(milestone: Milestone, resource_id: str) -> dict[str, Any]:
    seq = milestone.sequence_order
    return {
        "tasks": [
            {
                "task_id": f"M{seq}_T1",
                "milestone_id": str(milestone.id),
                "title": f"Lý thuyết cốt lõi cột mốc {seq}",
                "description": f"Đọc tài liệu và nắm vững khái niệm cột mốc {seq}",
                "task_type": "THEORY",
                "learning_objective": f"Hiểu rõ nền tảng cột mốc {seq}",
                "completion_criteria": f"Tóm tắt được nguyên lý cột mốc {seq}",
                "concept_ids": [f"concept-{seq}"],
                "covered_outcome_ids": [f"M{seq}-O1"],
                "resource_ids": [resource_id],
                "estimated_minutes": 60,
            },
            {
                "task_id": f"M{seq}_T2",
                "milestone_id": str(milestone.id),
                "title": f"Thực hành bài tập cột mốc {seq}",
                "description": f"Xây dựng bài tập thực tế áp dụng cột mốc {seq}",
                "task_type": "PRACTICE",
                "learning_objective": f"Vận dụng thành thạo cột mốc {seq}",
                "completion_criteria": f"Chạy xanh toàn bộ unit test cột mốc {seq}",
                "concept_ids": [f"concept-{seq}"],
                "covered_outcome_ids": [f"M{seq}-O1"],
                "resource_ids": [resource_id],
                "estimated_minutes": 60,
            },
        ],
        "dependencies": [
            {
                "predecessor_id": f"M{seq}_T1",
                "successor_id": f"M{seq}_T2",
                "is_mandatory": True,
            }
        ],
    }


def _extract_target_milestone(
    user_prompt: str, milestones: Sequence[Milestone]
) -> Milestone | None:
    for m in milestones:
        if f"MILESTONE_IDS: [{m.id}]" in user_prompt:
            return m
    return None


class _DeterministicMilestoneLLM:
    """Stub LLM that simulates latency, tracks peak concurrency, and can fail specific milestones."""

    model_identifier = "stub-deterministic-phase5"

    def __init__(
        self,
        *,
        milestones: Sequence[Milestone],
        resource_id: str,
        delay_seconds: float = 0.0,
        timeout_milestone_sequences: set[int] | None = None,
        require_simultaneous_calls: int = 0,
        barrier_timeout_seconds: float = 2.0,
    ) -> None:
        self._milestones = list(milestones)
        self._resource_id = resource_id
        self._delay_seconds = delay_seconds
        self.timeout_milestone_sequences: set[int] = set(timeout_milestone_sequences or ())
        self._require_simultaneous_calls = require_simultaneous_calls
        self._barrier_timeout_seconds = barrier_timeout_seconds
        self._all_simultaneous_event = asyncio.Event()
        self.active_calls = 0
        self.peak_concurrent_calls = 0
        self.called_sequences: list[int] = []

    async def generate_structured(
        self,
        *,
        system_prompt: str = "",
        user_prompt: str = "",
        response_schema: dict[str, Any] | type[Any] | None = None,
        tools: Sequence[LLMToolDeclarationDTO | dict[str, Any]] | None = None,
        tool_executor: LLMToolExecutor | None = None,
        max_tool_calls: int = 2,
        thinking_level: str | None = None,
        timeout_seconds: float | None = None,
        tool_call_timeout_seconds: float | None = None,
    ) -> LLMGenerationResult:
        # Handle quality critic calls immediately as PASS
        if (
            "[INDEPENDENT_CRITIC:" in system_prompt
            or "[INDEPENDENT_CRITIC:" in user_prompt
            or "QUALITY_CRITIC" in system_prompt
        ):
            return LLMGenerationResult(
                payload={"verdict": "PASS", "issues": []},
                prompt_tokens=10,
                output_tokens=10,
                thinking_tokens=0,
                model_id=self.model_identifier,
            )

        milestone = _extract_target_milestone(user_prompt, self._milestones)
        assert milestone is not None, "Could not identify target milestone from prompt"

        self.active_calls += 1
        self.peak_concurrent_calls = max(self.peak_concurrent_calls, self.active_calls)
        self.called_sequences.append(milestone.sequence_order)
        if (
            self._require_simultaneous_calls > 0
            and self.active_calls >= self._require_simultaneous_calls
        ):
            self._all_simultaneous_event.set()
        try:
            if self._require_simultaneous_calls > 0:
                await asyncio.wait_for(
                    self._all_simultaneous_event.wait(),
                    timeout=self._barrier_timeout_seconds,
                )
            if self._delay_seconds > 0:
                await asyncio.sleep(self._delay_seconds)
            if milestone.sequence_order in self.timeout_milestone_sequences:
                raise TimeoutError(f"Simulated gateway timeout on M{milestone.sequence_order}")
            return LLMGenerationResult(
                payload=_make_valid_milestone_payload(milestone, self._resource_id),
                prompt_tokens=100,
                output_tokens=80,
                thinking_tokens=0,
                model_id=self.model_identifier,
            )
        finally:
            self.active_calls -= 1


# ---------------------------------------------------------------------------
# 1. True 1-Wave Concurrency Tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("milestone_count", "ceiling", "expected"),
    [
        (0, 4, 0),
        (1, 4, 1),
        (2, 4, 2),
        (3, 4, 3),
        (4, 4, 4),
        (6, 4, 4),
        (4, 2, 2),
    ],
)
def test_calculate_dynamic_subjob_concurrency_runs_1_to_4_milestones_in_single_wave(
    milestone_count: int,
    ceiling: int,
    expected: int,
) -> None:
    assert calculate_dynamic_subjob_concurrency(milestone_count, ceiling=ceiling) == expected


@pytest.mark.asyncio
async def test_four_milestones_execute_in_single_parallel_wave() -> None:
    user_id, goal, roadmap, milestones, avail = _make_four_milestone_fixture()
    res = LearningResource(
        resource_id=compute_deterministic_resource_id(
            url="https://docs.python.org/3/", title="Python Docs"
        ),
        title="Python Docs",
        url="https://docs.python.org/3/",
        type="DOCS",
        description="Official docs",
    )
    llm = _DeterministicMilestoneLLM(
        milestones=milestones,
        resource_id=res.resource_id,
        require_simultaneous_calls=4,
    )
    decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=llm,
        knowledge_base=_FakeKnowledgeBasePort([res]),
        enable_tier3_judge=False,
        user_id=user_id,
        goal_id=goal.id,
        roadmap_id=roadmap.id,
        max_concurrency=4,
    )

    result = await decomposer.decompose_and_validate(
        goal=goal,
        roadmap=roadmap,
        milestones=milestones,
        availability=avail,
        learner_profile=LearnerProfileDTO(
            user_id=user_id,
            opt_session_minutes=60,
            estimation_bias_beta=1.0,
            peak_productivity_slots={},
        ),
        reference_date=date(2026, 6, 1),
    )

    # All 4 milestones must enter generate_structured simultaneously in 1 wave
    # (deterministic barrier — avoids CI wall-clock flakiness under coverage)
    assert llm.peak_concurrent_calls == 4
    assert llm._all_simultaneous_event.is_set()
    assert len(result.validated_proposal_data["tasks"]) == 8


# ---------------------------------------------------------------------------
# 2. Bounded External Prefetch Latency Test
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_prefetch_url_verification_runs_concurrently_and_caps_slow_probes() -> None:
    user_id, goal, roadmap, milestones, _ = _make_four_milestone_fixture()
    m1 = milestones[0]
    candidates = [
        LearningResource(
            resource_id=f"res-{i}",
            title=f"Resource {i}",
            url=f"https://example.org/doc-{i}",
            type="DOCS",
            description=f"Doc {i}",
        )
        for i in range(6)
    ]

    async def _slow_or_fast_probe(url: str) -> bool:
        if url.endswith("doc-0") or url.endswith("doc-1"):
            await asyncio.sleep(0.01)
            return True
        # Remaining 4 probes hang for 2.0s each (8s if sequential!)
        await asyncio.sleep(2.0)
        return True

    decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=_DeterministicMilestoneLLM(milestones=[m1], resource_id="res-0"),
        knowledge_base=_FakeKnowledgeBasePort([]),
        enable_tier3_judge=False,
        user_id=user_id,
        goal_id=goal.id,
        roadmap_id=roadmap.id,
        max_concurrency=4,
        url_verify_timeout_seconds=0.15,
    )

    with (
        patch(
            "src.planning.application.services.milestone_scoped_decomposer.discover_curated_official_resources",
            return_value=candidates,
        ),
        patch(
            "src.planning.application.services.milestone_scoped_decomposer.verify_official_url_live",
            side_effect=_slow_or_fast_probe,
        ),
    ):
        t0 = time.monotonic()
        prefetched = await decomposer._prefetch_resources_for_milestones([m1])
        elapsed = time.monotonic() - t0

    assert elapsed < 1.0, f"Prefetch should be bounded by timeout, took {elapsed:.2f}s"
    returned_ids = {r.resource_id for r in prefetched[m1.id]}
    assert returned_ids == {"res-0", "res-1"}


# ---------------------------------------------------------------------------
# 3. Timeout Before First Response -> Releases Quota & Emits resumable=False
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_timeout_before_first_response_releases_quota_and_emits_non_resumable() -> None:
    user_id, goal, roadmap, milestones, avail = _make_four_milestone_fixture()
    res = LearningResource(
        resource_id=compute_deterministic_resource_id(
            url="https://docs.python.org/3/", title="Python Docs"
        ),
        title="Python Docs",
        url="https://docs.python.org/3/",
        type="DOCS",
        description="Official docs",
    )
    llm = _DeterministicMilestoneLLM(
        milestones=milestones,
        resource_id=res.resource_id,
        timeout_milestone_sequences={1, 2, 3, 4},
    )
    quota_facade = _RecordingQuotaFacade()
    sse_store = InMemorySseJobStore()
    checkpoint_store = InMemoryMilestoneCheckpointStore(durable=True)
    job_id = generate_uuid7()
    reservation_id = generate_uuid7()
    await sse_store.create_job(
        job_id=job_id,
        user_id=user_id,
        roadmap_id=roadmap.id,
        reservation_id=reservation_id,
        job_type="SCHEDULE_PROPOSAL_GEN",
        operation=f"SCHEDULE_PROPOSAL_GEN:{roadmap.id}",
    )

    uc = ExecuteScheduleProposalGenerationUseCase(
        goal_repo=_FakeGoalRepo(goal),
        roadmap_repo=_FakeRoadmapRepo(roadmap),
        milestone_repo=_FakeMilestoneRepo(milestones),
        proposal_repo=_FakeProposalRepo(),
        availability_query_port=_FakeAvailabilityPort(avail),
        learner_profile_port=_FakeLearnerProfilePort(user_id),
        execution_sync_port=_FakeExecSyncPort(),
        quota_facade=quota_facade,
        llm_provider=llm,
        sse_job_store=sse_store,
        uow=_FakeUoW(),
        enable_tier3_judge=False,
        knowledge_base=_FakeKnowledgeBasePort([res]),
        user_query_port=_FakeUserQueryPort(user_id),
        checkpoint_store=checkpoint_store,
    )

    with pytest.raises(MilestoneDecompositionTimeoutError) as exc_info:
        await uc.execute(
            job_id=job_id,
            user_id=user_id,
            roadmap_id=roadmap.id,
            reservation_id=reservation_id,
            decomposer_architecture_mode="milestone_scoped",
        )

    assert exc_info.value.completed_milestones == 0
    assert exc_info.value.total_milestones == 4
    assert exc_info.value.resumable is False

    # Quota cleanly released, never committed
    assert quota_facade.committed == []
    assert quota_facade.released == [(reservation_id, "AI_GATEWAY_TIMEOUT")]

    job = await sse_store.get_job_for_user(job_id=job_id, user_id=user_id)
    assert job is not None
    failed_events = [e for e in job.events if e.event == "failed"]
    assert len(failed_events) == 1
    data = failed_events[0].data
    assert data["error_code"] == "AI_GATEWAY_TIMEOUT"
    assert data["completed_milestones"] == 0
    assert data["total_milestones"] == 4
    assert data["resumable"] is False


# ---------------------------------------------------------------------------
# 4. Partial Progress Timeout (M1-M3 cached, M4 timeout) & Seamless Retry
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_partial_timeout_caches_m1_m3_and_retry_resumes_only_m4_with_zero_duplicates() -> (
    None
):
    user_id, goal, roadmap, milestones, avail = _make_four_milestone_fixture()
    res = LearningResource(
        resource_id=compute_deterministic_resource_id(
            url="https://docs.python.org/3/", title="Python Docs"
        ),
        title="Python Docs",
        url="https://docs.python.org/3/",
        type="DOCS",
        description="Official docs",
    )
    llm = _DeterministicMilestoneLLM(
        milestones=milestones,
        resource_id=res.resource_id,
        timeout_milestone_sequences={4},
    )
    quota_facade = _RecordingQuotaFacade()
    proposal_repo = _FakeProposalRepo()
    sse_store = InMemorySseJobStore()
    checkpoint_store = InMemoryMilestoneCheckpointStore(durable=True)

    # --- Run 1: M1-M3 succeed and are saved to checkpoint_store, M4 times out ---
    job_id_1 = generate_uuid7()
    reservation_id_1 = generate_uuid7()
    await sse_store.create_job(
        job_id=job_id_1,
        user_id=user_id,
        roadmap_id=roadmap.id,
        reservation_id=reservation_id_1,
        job_type="SCHEDULE_PROPOSAL_GEN",
        operation=f"SCHEDULE_PROPOSAL_GEN:{roadmap.id}",
    )

    uc = ExecuteScheduleProposalGenerationUseCase(
        goal_repo=_FakeGoalRepo(goal),
        roadmap_repo=_FakeRoadmapRepo(roadmap),
        milestone_repo=_FakeMilestoneRepo(milestones),
        proposal_repo=proposal_repo,
        availability_query_port=_FakeAvailabilityPort(avail),
        learner_profile_port=_FakeLearnerProfilePort(user_id),
        execution_sync_port=_FakeExecSyncPort(),
        quota_facade=quota_facade,
        llm_provider=llm,
        sse_job_store=sse_store,
        uow=_FakeUoW(),
        enable_tier3_judge=False,
        knowledge_base=_FakeKnowledgeBasePort([res]),
        user_query_port=_FakeUserQueryPort(user_id),
        checkpoint_store=checkpoint_store,
    )

    with pytest.raises(MilestoneDecompositionTimeoutError) as exc_info:
        await uc.execute(
            job_id=job_id_1,
            user_id=user_id,
            roadmap_id=roadmap.id,
            reservation_id=reservation_id_1,
            decomposer_architecture_mode="milestone_scoped",
        )

    assert exc_info.value.completed_milestones == 3
    assert exc_info.value.total_milestones == 4
    assert exc_info.value.resumable is True
    assert exc_info.value.failed_milestone_sequence == 4

    # Quota released cleanly for Run 1, never committed
    assert quota_facade.committed == []
    assert quota_facade.released == [(reservation_id_1, "AI_GATEWAY_TIMEOUT")]

    job_1 = await sse_store.get_job_for_user(job_id=job_id_1, user_id=user_id)
    assert job_1 is not None
    failed_events = [e for e in job_1.events if e.event == "failed"]
    assert len(failed_events) == 1
    assert failed_events[0].data["error_code"] == "AI_GATEWAY_TIMEOUT"
    assert failed_events[0].data["completed_milestones"] == 3
    assert failed_events[0].data["total_milestones"] == 4
    assert failed_events[0].data["resumable"] is True

    # --- Run 2 (Retry): M4 succeeds, M1-M3 served from checkpoint store ---
    llm.called_sequences.clear()
    llm.timeout_milestone_sequences.clear()

    job_id_2 = generate_uuid7()
    reservation_id_2 = generate_uuid7()
    await sse_store.create_job(
        job_id=job_id_2,
        user_id=user_id,
        roadmap_id=roadmap.id,
        reservation_id=reservation_id_2,
        job_type="SCHEDULE_PROPOSAL_GEN",
        operation=f"SCHEDULE_PROPOSAL_GEN:{roadmap.id}",
    )

    saved_proposal = await uc.execute(
        job_id=job_id_2,
        user_id=user_id,
        roadmap_id=roadmap.id,
        reservation_id=reservation_id_2,
        decomposer_architecture_mode="milestone_scoped",
    )

    # ONLY M4 invoked LLM on retry! M1-M3 hit Redis/in-memory checkpoint store
    assert llm.called_sequences == [4]

    # Quota committed ONCE (for Run 2 only); Run 1 remained released
    assert len(quota_facade.committed) == 1
    assert quota_facade.committed[0][0] == reservation_id_2
    assert quota_facade.released == [(reservation_id_1, "AI_GATEWAY_TIMEOUT")]

    # Proposal has exact 4 milestones' tasks (2 tasks each = 8 tasks), zero duplicates
    assert saved_proposal.status == ScheduleProposalStatus.DRAFT
    tasks = saved_proposal.proposal_data["tasks"]
    assert len(tasks) == 8
    milestone_counts: dict[str, int] = {}
    for task in tasks:
        mid = str(task["milestone_id"])
        milestone_counts[mid] = milestone_counts.get(mid, 0) + 1
    assert set(milestone_counts.keys()) == {str(m.id) for m in milestones}
    assert all(count == 2 for count in milestone_counts.values())

    # Progress events on Run 2 confirm 3 checkpoint hits + 1 fresh AI completion
    job_2 = await sse_store.get_job_for_user(job_id=job_id_2, user_id=user_id)
    assert job_2 is not None
    progress_events = [e for e in job_2.events if isinstance(e.data.get("milestone_sequence"), int)]
    assert len(progress_events) == 4
    checkpoint_seqs = {
        e.data["milestone_sequence"] for e in progress_events if e.data["from_checkpoint"] is True
    }
    fresh_seqs = {
        e.data["milestone_sequence"] for e in progress_events if e.data["from_checkpoint"] is False
    }
    assert checkpoint_seqs == {1, 2, 3}
    assert fresh_seqs == {4}


# ---------------------------------------------------------------------------
# 5. Duplicate Job Submission / Idempotency Verification
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_duplicate_job_submission_is_idempotent_and_reserves_quota_once() -> None:
    user_id, goal, roadmap, milestones, avail = _make_four_milestone_fixture()
    quota_facade = _RecordingQuotaFacade()
    sse_store = InMemorySseJobStore()

    initiator = InitiateScheduleProposalGenerationUseCase(
        roadmap_repo=_FakeRoadmapRepo(roadmap),
        milestone_repo=_FakeMilestoneRepo(milestones),
        quota_facade=quota_facade,
        sse_job_store=sse_store,
        uow=_FakeUoW(),
        goal_repo=_FakeGoalRepo(goal),
        proposal_repo=_FakeProposalRepo(),
        availability_query_port=_FakeAvailabilityPort(avail),
        execution_sync_port=_FakeExecSyncPort(),
        user_query_port=_FakeUserQueryPort(user_id),
    )

    ticket_1 = await initiator.execute(
        user_id=user_id,
        roadmap_id=roadmap.id,
        idempotency_key="retry-proposal-key-001",
        run_inline=False,
    )
    ticket_2 = await initiator.execute(
        user_id=user_id,
        roadmap_id=roadmap.id,
        idempotency_key="retry-proposal-key-001",
        run_inline=False,
    )

    assert ticket_1.is_existing is False
    assert ticket_2.is_existing is True
    assert ticket_2.job_id == ticket_1.job_id
    assert ticket_2.reservation_id == ticket_1.reservation_id
    assert len(quota_facade.reserved) == 1


# ---------------------------------------------------------------------------
# 6. Phase 0 P1B Follow-up Regression Tests:
#    - Durable vs. Degraded Redis Checkpoint resumable accuracy
#    - Read-TX rollback before long LLM decomposition
# ---------------------------------------------------------------------------


class _FailingRedisClient:
    """Fake Redis client that raises ConnectionError on every get/set."""

    async def get(self, key: str) -> str | None:
        raise ConnectionError("Redis unavailable (get)")

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        raise ConnectionError("Redis unavailable (set)")

    async def aclose(self) -> None:
        return None


class _HealthyFakeRedisClient:
    """Fake healthy Redis client backed by an in-process dict for testing durable writes."""

    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self.data.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.data[key] = value

    async def aclose(self) -> None:
        return None


@pytest.mark.asyncio
async def test_redis_checkpoint_degraded_to_memory_fallback_emits_resumable_false() -> None:
    user_id, goal, roadmap, milestones, avail = _make_four_milestone_fixture()
    res = LearningResource(
        resource_id=compute_deterministic_resource_id(
            url="https://docs.python.org/3/", title="Python Docs"
        ),
        title="Python Docs",
        url="https://docs.python.org/3/",
        type="DOCS",
        description="Official docs",
    )
    llm = _DeterministicMilestoneLLM(
        milestones=milestones,
        resource_id=res.resource_id,
        timeout_milestone_sequences={4},
    )
    quota_facade = _RecordingQuotaFacade()
    sse_store = InMemorySseJobStore()
    checkpoint_store = RedisMilestoneCheckpointStore(redis_client=_FailingRedisClient())

    job_id = generate_uuid7()
    reservation_id = generate_uuid7()
    await sse_store.create_job(
        job_id=job_id,
        user_id=user_id,
        roadmap_id=roadmap.id,
        reservation_id=reservation_id,
        job_type="SCHEDULE_PROPOSAL_GEN",
        operation=f"SCHEDULE_PROPOSAL_GEN:{roadmap.id}",
    )

    uc = ExecuteScheduleProposalGenerationUseCase(
        goal_repo=_FakeGoalRepo(goal),
        roadmap_repo=_FakeRoadmapRepo(roadmap),
        milestone_repo=_FakeMilestoneRepo(milestones),
        proposal_repo=_FakeProposalRepo(),
        availability_query_port=_FakeAvailabilityPort(avail),
        learner_profile_port=_FakeLearnerProfilePort(user_id),
        execution_sync_port=_FakeExecSyncPort(),
        quota_facade=quota_facade,
        llm_provider=llm,
        sse_job_store=sse_store,
        uow=_FakeUoW(),
        enable_tier3_judge=False,
        knowledge_base=_FakeKnowledgeBasePort([res]),
        user_query_port=_FakeUserQueryPort(user_id),
        checkpoint_store=checkpoint_store,
    )

    with pytest.raises(MilestoneDecompositionTimeoutError) as exc_info:
        await uc.execute(
            job_id=job_id,
            user_id=user_id,
            roadmap_id=roadmap.id,
            reservation_id=reservation_id,
            decomposer_architecture_mode="milestone_scoped",
        )

    assert exc_info.value.completed_milestones == 3
    assert exc_info.value.total_milestones == 4
    assert checkpoint_store.is_durable is False
    assert exc_info.value.resumable is False

    job = await sse_store.get_job_for_user(job_id=job_id, user_id=user_id)
    assert job is not None
    failed_events = [e for e in job.events if e.event == "failed"]
    assert len(failed_events) == 1
    assert failed_events[0].data["error_code"] == "AI_GATEWAY_TIMEOUT"
    assert failed_events[0].data["completed_milestones"] == 3
    assert failed_events[0].data["total_milestones"] == 4
    assert failed_events[0].data["resumable"] is False


@pytest.mark.asyncio
async def test_redis_checkpoint_healthy_emits_resumable_true() -> None:
    user_id, goal, roadmap, milestones, avail = _make_four_milestone_fixture()
    res = LearningResource(
        resource_id=compute_deterministic_resource_id(
            url="https://docs.python.org/3/", title="Python Docs"
        ),
        title="Python Docs",
        url="https://docs.python.org/3/",
        type="DOCS",
        description="Official docs",
    )
    llm = _DeterministicMilestoneLLM(
        milestones=milestones,
        resource_id=res.resource_id,
        timeout_milestone_sequences={4},
    )
    quota_facade = _RecordingQuotaFacade()
    sse_store = InMemorySseJobStore()
    fake_redis = _HealthyFakeRedisClient()
    checkpoint_store = RedisMilestoneCheckpointStore(redis_client=fake_redis)

    job_id = generate_uuid7()
    reservation_id = generate_uuid7()
    await sse_store.create_job(
        job_id=job_id,
        user_id=user_id,
        roadmap_id=roadmap.id,
        reservation_id=reservation_id,
        job_type="SCHEDULE_PROPOSAL_GEN",
        operation=f"SCHEDULE_PROPOSAL_GEN:{roadmap.id}",
    )

    uc = ExecuteScheduleProposalGenerationUseCase(
        goal_repo=_FakeGoalRepo(goal),
        roadmap_repo=_FakeRoadmapRepo(roadmap),
        milestone_repo=_FakeMilestoneRepo(milestones),
        proposal_repo=_FakeProposalRepo(),
        availability_query_port=_FakeAvailabilityPort(avail),
        learner_profile_port=_FakeLearnerProfilePort(user_id),
        execution_sync_port=_FakeExecSyncPort(),
        quota_facade=quota_facade,
        llm_provider=llm,
        sse_job_store=sse_store,
        uow=_FakeUoW(),
        enable_tier3_judge=False,
        knowledge_base=_FakeKnowledgeBasePort([res]),
        user_query_port=_FakeUserQueryPort(user_id),
        checkpoint_store=checkpoint_store,
    )

    with pytest.raises(MilestoneDecompositionTimeoutError) as exc_info:
        await uc.execute(
            job_id=job_id,
            user_id=user_id,
            roadmap_id=roadmap.id,
            reservation_id=reservation_id,
            decomposer_architecture_mode="milestone_scoped",
        )

    assert exc_info.value.completed_milestones == 3
    assert exc_info.value.total_milestones == 4
    assert len(fake_redis.data) == 3
    assert checkpoint_store.is_durable is True
    assert exc_info.value.resumable is True

    job = await sse_store.get_job_for_user(job_id=job_id, user_id=user_id)
    assert job is not None
    failed_events = [e for e in job.events if e.event == "failed"]
    assert len(failed_events) == 1
    assert failed_events[0].data["resumable"] is True


@pytest.mark.asyncio
async def test_ephemeral_in_memory_checkpoint_store_emits_resumable_false() -> None:
    user_id, goal, roadmap, milestones, avail = _make_four_milestone_fixture()
    res = LearningResource(
        resource_id=compute_deterministic_resource_id(
            url="https://docs.python.org/3/", title="Python Docs"
        ),
        title="Python Docs",
        url="https://docs.python.org/3/",
        type="DOCS",
        description="Official docs",
    )
    llm = _DeterministicMilestoneLLM(
        milestones=milestones,
        resource_id=res.resource_id,
        timeout_milestone_sequences={4},
    )
    sse_store = InMemorySseJobStore()
    checkpoint_store = InMemoryMilestoneCheckpointStore()
    assert checkpoint_store.is_durable is False

    job_id = generate_uuid7()
    reservation_id = generate_uuid7()
    await sse_store.create_job(
        job_id=job_id,
        user_id=user_id,
        roadmap_id=roadmap.id,
        reservation_id=reservation_id,
        job_type="SCHEDULE_PROPOSAL_GEN",
        operation=f"SCHEDULE_PROPOSAL_GEN:{roadmap.id}",
    )

    uc = ExecuteScheduleProposalGenerationUseCase(
        goal_repo=_FakeGoalRepo(goal),
        roadmap_repo=_FakeRoadmapRepo(roadmap),
        milestone_repo=_FakeMilestoneRepo(milestones),
        proposal_repo=_FakeProposalRepo(),
        availability_query_port=_FakeAvailabilityPort(avail),
        learner_profile_port=_FakeLearnerProfilePort(user_id),
        execution_sync_port=_FakeExecSyncPort(),
        quota_facade=_RecordingQuotaFacade(),
        llm_provider=llm,
        sse_job_store=sse_store,
        uow=_FakeUoW(),
        enable_tier3_judge=False,
        knowledge_base=_FakeKnowledgeBasePort([res]),
        user_query_port=_FakeUserQueryPort(user_id),
        checkpoint_store=checkpoint_store,
    )

    with pytest.raises(MilestoneDecompositionTimeoutError) as exc_info:
        await uc.execute(
            job_id=job_id,
            user_id=user_id,
            roadmap_id=roadmap.id,
            reservation_id=reservation_id,
            decomposer_architecture_mode="milestone_scoped",
        )

    assert exc_info.value.completed_milestones == 3
    assert exc_info.value.resumable is False
    job = await sse_store.get_job_for_user(job_id=job_id, user_id=user_id)
    assert job is not None
    failed_events = [e for e in job.events if e.event == "failed"]
    assert len(failed_events) == 1
    assert failed_events[0].data["resumable"] is False


@pytest.mark.asyncio
async def test_execute_proposal_generation_releases_read_tx_before_llm_decomposition() -> None:
    user_id, goal, roadmap, milestones, avail = _make_four_milestone_fixture()
    res = LearningResource(
        resource_id=compute_deterministic_resource_id(
            url="https://docs.python.org/3/", title="Python Docs"
        ),
        title="Python Docs",
        url="https://docs.python.org/3/",
        type="DOCS",
        description="Official docs",
    )
    events_log: list[str] = []

    class _TracingUoW(_FakeUoW):
        async def rollback(self) -> None:
            events_log.append("uow_rollback")
            await super().rollback()

        async def commit(self) -> None:
            events_log.append("uow_commit")
            await super().commit()

    class _TracingLLM(_DeterministicMilestoneLLM):
        async def generate_structured(
            self,
            *,
            system_prompt: str = "",
            user_prompt: str = "",
            response_schema: dict[str, Any] | type[Any] | None = None,
            tools: Sequence[LLMToolDeclarationDTO | dict[str, Any]] | None = None,
            tool_executor: LLMToolExecutor | None = None,
            max_tool_calls: int = 2,
            thinking_level: str | None = None,
            timeout_seconds: float | None = None,
            tool_call_timeout_seconds: float | None = None,
        ) -> LLMGenerationResult:
            events_log.append("llm_call")
            return await super().generate_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_schema=response_schema,
                tools=tools,
                tool_executor=tool_executor,
                max_tool_calls=max_tool_calls,
                thinking_level=thinking_level,
                timeout_seconds=timeout_seconds,
                tool_call_timeout_seconds=tool_call_timeout_seconds,
            )

    uow = _TracingUoW()
    llm = _TracingLLM(milestones=milestones, resource_id=res.resource_id)
    sse_store = InMemorySseJobStore()
    job_id = generate_uuid7()
    reservation_id = generate_uuid7()
    await sse_store.create_job(
        job_id=job_id,
        user_id=user_id,
        roadmap_id=roadmap.id,
        reservation_id=reservation_id,
        job_type="SCHEDULE_PROPOSAL_GEN",
        operation=f"SCHEDULE_PROPOSAL_GEN:{roadmap.id}",
    )

    uc = ExecuteScheduleProposalGenerationUseCase(
        goal_repo=_FakeGoalRepo(goal),
        roadmap_repo=_FakeRoadmapRepo(roadmap),
        milestone_repo=_FakeMilestoneRepo(milestones),
        proposal_repo=_FakeProposalRepo(),
        availability_query_port=_FakeAvailabilityPort(avail),
        learner_profile_port=_FakeLearnerProfilePort(user_id),
        execution_sync_port=_FakeExecSyncPort(),
        quota_facade=_RecordingQuotaFacade(),
        llm_provider=llm,
        sse_job_store=sse_store,
        uow=uow,
        enable_tier3_judge=False,
        knowledge_base=_FakeKnowledgeBasePort([res]),
        user_query_port=_FakeUserQueryPort(user_id),
        checkpoint_store=InMemoryMilestoneCheckpointStore(),
    )

    await uc.execute(
        job_id=job_id,
        user_id=user_id,
        roadmap_id=roadmap.id,
        reservation_id=reservation_id,
        decomposer_architecture_mode="milestone_scoped",
    )

    assert "uow_rollback" in events_log
    assert "llm_call" in events_log
    assert events_log.index("uow_rollback") < events_log.index("llm_call")
    assert events_log[-1] == "uow_commit"


# ---------------------------------------------------------------------------
# 7. Stage 1 (P0): JobBudgetClock, Pre-Persistence Guard, and Timeout Taxonomy
# ---------------------------------------------------------------------------


def test_job_budget_clock_dynamic_prefetch_shrinkage_and_budget_extension() -> None:
    from src.planning.application.services.milestone_scoped_decomposer import JobBudgetClock
    from src.shared_kernel.application.llm_port import PipelineBudgetExhaustedError

    fake_now = [100.0]
    clock = JobBudgetClock(
        job_started_at=100.0,
        total_budget_seconds=55.0,
        finalize_reserve_seconds=6.0,
        now_fn=lambda: fake_now[0],
    )

    # Fresh job: full prefetch cap (5.0s) available
    assert clock.compute_prefetch_budget(cap_seconds=5.0, min_wave_llm_seconds=20.0) == 5.0
    assert clock.compute_attempt_timeout(attempt_cap_seconds=36.0) == 36.0

    # Setup consumes 26s -> remaining = 29s -> available after 20s wave + 6s finalize = 3.0s
    fake_now[0] = 126.0
    assert clock.compute_prefetch_budget(cap_seconds=5.0, min_wave_llm_seconds=20.0) == 3.0
    assert clock.compute_attempt_timeout(attempt_cap_seconds=36.0) == 23.0

    # Setup consumes 30s -> remaining = 25s -> available for prefetch <= 0 -> 0.0s
    fake_now[0] = 130.0
    assert clock.compute_prefetch_budget(cap_seconds=5.0, min_wave_llm_seconds=20.0) == 0.0

    # Multi-wave extension scales from original job_started_at (includes setup time!)
    clock.extend_budget(97.0)
    assert clock.job_deadline == 197.0
    assert clock.remaining_seconds() == 67.0

    # Reaching finalize reserve blocks new AI attempts with PIPELINE_BUDGET_EXHAUSTED
    fake_now[0] = 191.5
    with pytest.raises(PipelineBudgetExhaustedError) as attempt_exc:
        clock.compute_attempt_timeout(attempt_cap_seconds=36.0)
    assert isinstance(attempt_exc.value, TimeoutError)
    assert attempt_exc.value.error_category == "PIPELINE_BUDGET_EXHAUSTED"

    # Past job_deadline triggers assert_can_persist()
    fake_now[0] = 197.0
    with pytest.raises(PipelineBudgetExhaustedError) as persist_exc:
        clock.assert_can_persist()
    assert persist_exc.value.error_category == "PIPELINE_BUDGET_EXHAUSTED"


@pytest.mark.asyncio
async def test_pre_persistence_deadline_guard_fires_when_enable_tier3_judge_is_false() -> None:
    from src.planning.application.services.milestone_scoped_decomposer import JobBudgetClock

    user_id, goal, roadmap, milestones, avail = _make_four_milestone_fixture()
    res = LearningResource(
        resource_id=compute_deterministic_resource_id(
            url="https://docs.python.org/3/", title="Python Docs"
        ),
        title="Python Docs",
        url="https://docs.python.org/3/",
        type="DOCS",
        description="Official docs",
    )

    fake_now = [1000.0]

    class _ClockAdvancingLLM(_DeterministicMilestoneLLM):
        async def generate_structured(
            self,
            *,
            system_prompt: str = "",
            user_prompt: str = "",
            response_schema: dict[str, Any] | type[Any] | None = None,
            tools: Sequence[LLMToolDeclarationDTO | dict[str, Any]] | None = None,
            tool_executor: LLMToolExecutor | None = None,
            max_tool_calls: int = 2,
            thinking_level: str | None = None,
            timeout_seconds: float | None = None,
            tool_call_timeout_seconds: float | None = None,
        ) -> LLMGenerationResult:
            out = await super().generate_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_schema=response_schema,
                tools=tools,
                tool_executor=tool_executor,
                max_tool_calls=max_tool_calls,
                thinking_level=thinking_level,
                timeout_seconds=timeout_seconds,
                tool_call_timeout_seconds=tool_call_timeout_seconds,
            )
            # Advance fake clock past deadline once the final milestone finishes
            if len(self.called_sequences) >= len(milestones):
                fake_now[0] = 1060.0
            return out

    clock = JobBudgetClock(
        job_started_at=1000.0,
        total_budget_seconds=55.0,
        finalize_reserve_seconds=6.0,
        now_fn=lambda: fake_now[0],
    )
    checkpoint_store = InMemoryMilestoneCheckpointStore(durable=True)
    decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=_ClockAdvancingLLM(milestones=milestones, resource_id=res.resource_id),
        knowledge_base=_FakeKnowledgeBasePort([res]),
        enable_tier3_judge=False,
        user_id=user_id,
        goal_id=goal.id,
        roadmap_id=roadmap.id,
        max_concurrency=4,
        checkpoint_store=checkpoint_store,
    )

    with pytest.raises(MilestoneDecompositionTimeoutError) as exc_info:
        await decomposer.decompose_and_validate(
            goal=goal,
            roadmap=roadmap,
            milestones=milestones,
            availability=avail,
            learner_profile=LearnerProfileDTO(
                user_id=user_id,
                opt_session_minutes=60,
                estimation_bias_beta=1.0,
                peak_productivity_slots={},
            ),
            reference_date=date(2026, 6, 1),
            budget_clock=clock,
        )

    assert exc_info.value.error_category == "PIPELINE_BUDGET_EXHAUSTED"
    assert exc_info.value.completed_milestones == 4
    assert exc_info.value.total_milestones == 4
    assert exc_info.value.resumable is True

    # Also verify ExecuteScheduleProposalGenerationUseCase aborts before DB commit on expired clock
    fake_now_uc = [2000.0]

    class _PostDecomposeExpiringProposalRepo(_FakeProposalRepo):
        async def save(self, proposal: ScheduleProposal) -> ScheduleProposal:
            return await super().save(proposal)

    class _ExpiringOnLastMilestoneLLM(_DeterministicMilestoneLLM):
        async def generate_structured(
            self,
            *,
            system_prompt: str = "",
            user_prompt: str = "",
            response_schema: dict[str, Any] | type[Any] | None = None,
            tools: Sequence[LLMToolDeclarationDTO | dict[str, Any]] | None = None,
            tool_executor: LLMToolExecutor | None = None,
            max_tool_calls: int = 2,
            thinking_level: str | None = None,
            timeout_seconds: float | None = None,
            tool_call_timeout_seconds: float | None = None,
        ) -> LLMGenerationResult:
            out = await super().generate_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_schema=response_schema,
                tools=tools,
                tool_executor=tool_executor,
                max_tool_calls=max_tool_calls,
                thinking_level=thinking_level,
                timeout_seconds=timeout_seconds,
                tool_call_timeout_seconds=tool_call_timeout_seconds,
            )
            if len(self.called_sequences) >= len(milestones):
                fake_now_uc[0] = 2060.0
            return out

    uow = _FakeUoW()
    proposal_repo = _PostDecomposeExpiringProposalRepo()
    quota_facade = _RecordingQuotaFacade()
    sse_store = InMemorySseJobStore()
    job_id = generate_uuid7()
    reservation_id = generate_uuid7()
    await sse_store.create_job(
        job_id=job_id,
        user_id=user_id,
        roadmap_id=roadmap.id,
        reservation_id=reservation_id,
        job_type="SCHEDULE_PROPOSAL_GEN",
        operation=f"SCHEDULE_PROPOSAL_GEN:{roadmap.id}",
    )
    uc_clock = JobBudgetClock(
        job_started_at=2000.0,
        total_budget_seconds=55.0,
        finalize_reserve_seconds=6.0,
        now_fn=lambda: fake_now_uc[0],
    )
    uc = ExecuteScheduleProposalGenerationUseCase(
        goal_repo=_FakeGoalRepo(goal),
        roadmap_repo=_FakeRoadmapRepo(roadmap),
        milestone_repo=_FakeMilestoneRepo(milestones),
        proposal_repo=proposal_repo,
        availability_query_port=_FakeAvailabilityPort(avail),
        learner_profile_port=_FakeLearnerProfilePort(user_id),
        execution_sync_port=_FakeExecSyncPort(),
        quota_facade=quota_facade,
        llm_provider=_ExpiringOnLastMilestoneLLM(
            milestones=milestones, resource_id=res.resource_id
        ),
        sse_job_store=sse_store,
        uow=uow,
        enable_tier3_judge=False,
        knowledge_base=_FakeKnowledgeBasePort([res]),
        user_query_port=_FakeUserQueryPort(user_id),
        checkpoint_store=InMemoryMilestoneCheckpointStore(durable=True),
    )

    with pytest.raises(MilestoneDecompositionTimeoutError) as uc_exc:
        await uc.execute(
            job_id=job_id,
            user_id=user_id,
            roadmap_id=roadmap.id,
            reservation_id=reservation_id,
            decomposer_architecture_mode="milestone_scoped",
            budget_clock=uc_clock,
        )
    assert uc_exc.value.error_category == "PIPELINE_BUDGET_EXHAUSTED"
    assert proposal_repo.saved == []
    assert quota_facade.committed == []
    assert quota_facade.released == [(reservation_id, "AI_GATEWAY_TIMEOUT")]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("exc_factory", "expected_category"),
    [
        ("local_queue", "LOCAL_QUEUE_TIMEOUT"),
        ("upstream", "UPSTREAM_REQUEST_TIMEOUT"),
        ("pipeline_budget", "PIPELINE_BUDGET_EXHAUSTED"),
    ],
)
async def test_milestone_decomposition_timeout_preserves_error_categories(
    exc_factory: str,
    expected_category: str,
) -> None:
    from src.shared_kernel.application.llm_port import (
        LocalQueueTimeoutError,
        UpstreamRequestTimeoutError,
    )

    user_id, goal, roadmap, milestones, avail = _make_four_milestone_fixture()
    res = LearningResource(
        resource_id=compute_deterministic_resource_id(
            url="https://docs.python.org/3/", title="Python Docs"
        ),
        title="Python Docs",
        url="https://docs.python.org/3/",
        type="DOCS",
        description="Official docs",
    )

    class _TypedTimeoutLLM(_DeterministicMilestoneLLM):
        async def generate_structured(
            self,
            *,
            system_prompt: str = "",
            user_prompt: str = "",
            response_schema: dict[str, Any] | type[Any] | None = None,
            tools: Sequence[LLMToolDeclarationDTO | dict[str, Any]] | None = None,
            tool_executor: LLMToolExecutor | None = None,
            max_tool_calls: int = 2,
            thinking_level: str | None = None,
            timeout_seconds: float | None = None,
            tool_call_timeout_seconds: float | None = None,
        ) -> LLMGenerationResult:
            milestone = _extract_target_milestone(user_prompt, self._milestones)
            if milestone is not None and milestone.sequence_order == 2:
                if exc_factory == "local_queue":
                    raise LocalQueueTimeoutError("local semaphore wait exceeded")
                if exc_factory == "upstream":
                    raise UpstreamRequestTimeoutError("gateway stalled")
            return await super().generate_structured(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_schema=response_schema,
                tools=tools,
                tool_executor=tool_executor,
                max_tool_calls=max_tool_calls,
                thinking_level=thinking_level,
                timeout_seconds=timeout_seconds,
                tool_call_timeout_seconds=tool_call_timeout_seconds,
            )

    decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=_TypedTimeoutLLM(milestones=milestones, resource_id=res.resource_id),
        knowledge_base=_FakeKnowledgeBasePort([res]),
        enable_tier3_judge=False,
        user_id=user_id,
        goal_id=goal.id,
        roadmap_id=roadmap.id,
        max_concurrency=4,
    )

    with pytest.raises(MilestoneDecompositionTimeoutError) as exc_info:
        await decomposer.decompose_and_validate(
            goal=goal,
            roadmap=roadmap,
            milestones=milestones,
            availability=avail,
            learner_profile=LearnerProfileDTO(
                user_id=user_id,
                opt_session_minutes=60,
                estimation_bias_beta=1.0,
                peak_productivity_slots={},
            ),
            reference_date=date(2026, 6, 1),
            pipeline_timeout_seconds=0.1 if exc_factory == "pipeline_budget" else 55.0,
        )

    assert exc_info.value.error_category == expected_category
    assert exc_info.value.prefetch_elapsed_ms is not None
    assert exc_info.value.prefetch_elapsed_ms >= 0
    if exc_factory == "pipeline_budget":
        assert exc_info.value.llm_timeout_granted_s is None
    else:
        assert exc_info.value.llm_timeout_granted_s is not None
        assert exc_info.value.llm_timeout_granted_s > 0.0


# ---------------------------------------------------------------------------
# Stage 2: Prefetch Aggregate Budget Fail-Open, Pre-Dispatch Check,
#          Deficit-Priority Ordering & Subjob Pool Budget Gate
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_prefetch_aggregate_budget_fail_open_preserves_partial_results_and_llm_budget() -> (
    None
):
    from src.planning.application.services.milestone_scoped_decomposer import JobBudgetClock

    user_id, goal, roadmap, milestones, avail = _make_four_milestone_fixture()
    m1, m2 = milestones[0], milestones[1]
    tier1_res = LearningResource(
        resource_id="res-tier1-shared",
        title="Tier 1 Existing Docs",
        url="https://docs.python.org/3/",
        type="DOCS",
        description="Tier 1 baseline",
    )
    tier2_m1_res = LearningResource(
        resource_id="grounded_m1_fast",
        title="M1 Fast Grounded Resource",
        url="https://fastapi.tiangolo.com/tutorial/",
        type="TUTORIAL",
        description="Fast Tier 2 hit",
    )

    fake_now = [1000.0]
    m2_cancelled = False
    m2_started = asyncio.Event()
    never_set = asyncio.Event()

    class _PartialSlowGroundedPort:
        def __init__(self) -> None:
            self.dispatched: list[str] = []

        async def discover_for_milestone(
            self,
            *,
            goal_title: str,
            milestone_title: str,
            concepts: Sequence[str],
            limit: int = 6,
            timeout_seconds: float | None = None,
            telemetry_callback: Any = None,
        ) -> list[LearningResource]:
            nonlocal m2_cancelled
            del goal_title, concepts, limit, timeout_seconds
            self.dispatched.append(milestone_title)
            if "Milestone 1" in milestone_title:
                # Wait until M2 is also running concurrently, then finish and expire prefetch budget
                await m2_started.wait()
                fake_now[0] += 5.5
                if telemetry_callback is not None:
                    telemetry_callback({"cache_hit": False, "url_probe_count": 1})
                return [tier2_m1_res]
            m2_started.set()
            try:
                await never_set.wait()
            except asyncio.CancelledError:
                m2_cancelled = True
                raise
            return []

    grounded_spy = _PartialSlowGroundedPort()
    llm = _DeterministicMilestoneLLM(
        milestones=[m1, m2],
        resource_id=tier1_res.resource_id,
        delay_seconds=0.0,
    )
    budget_clock = JobBudgetClock(
        job_started_at=fake_now[0],
        total_budget_seconds=55.0,
        finalize_reserve_seconds=6.0,
        now_fn=lambda: fake_now[0],
    )
    decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=llm,
        knowledge_base=_FakeKnowledgeBasePort([tier1_res]),
        grounded_resource_discovery=grounded_spy,  # type: ignore[arg-type]
        enable_tier3_judge=False,
        user_id=user_id,
        goal_id=goal.id,
        roadmap_id=roadmap.id,
        max_concurrency=4,
    )

    # Direct prefetch check: M1 Tier 2 result preserved, M2 Tier 1 preserved, M2 slow Tier 2 cancelled
    prefetched = await decomposer._prefetch_resources_for_milestones(
        [m1, m2],
        goal_title=goal.title,
        budget_seconds=5.0,
        clock_now_fn=lambda: fake_now[0],
    )
    assert m2_cancelled is True
    assert {r.resource_id for r in prefetched[m1.id]} == {
        tier1_res.resource_id,
        tier2_m1_res.resource_id,
    }
    assert {r.resource_id for r in prefetched[m2.id]} == {tier1_res.resource_id}

    # End-to-end decompose_and_validate: even after prefetch hits its 5s cap, LLM still has > 40s left!
    fake_now[0] = 2000.0
    m2_cancelled = False
    m2_started.clear()
    budget_clock = JobBudgetClock(
        job_started_at=fake_now[0],
        total_budget_seconds=55.0,
        finalize_reserve_seconds=6.0,
        now_fn=lambda: fake_now[0],
    )
    result = await decomposer.decompose_and_validate(
        goal=goal,
        roadmap=roadmap,
        milestones=[m1, m2],
        availability=avail,
        learner_profile=LearnerProfileDTO(
            user_id=user_id,
            opt_session_minutes=60,
            estimation_bias_beta=1.0,
            peak_productivity_slots={},
        ),
        reference_date=date(2026, 6, 1),
        budget_clock=budget_clock,
    )
    assert m2_cancelled is True
    assert budget_clock.prefetch_elapsed_seconds == pytest.approx(5.5)
    assert budget_clock.remaining_for_ai_seconds() > 40.0
    assert len(result.validated_proposal_data["tasks"]) == 4


@pytest.mark.asyncio
async def test_prefetch_pre_dispatch_budget_check_skips_tier2_when_below_minimum(
    caplog: pytest.LogCaptureFixture,
) -> None:
    user_id, goal, roadmap, milestones, _ = _make_four_milestone_fixture()
    m1, m2 = milestones[0], milestones[1]
    dispatched: list[str] = []

    class _CountingGroundedPort:
        async def discover_for_milestone(
            self,
            *,
            goal_title: str,
            milestone_title: str,
            concepts: Sequence[str],
            limit: int = 6,
        ) -> list[LearningResource]:
            del goal_title, concepts, limit
            dispatched.append(milestone_title)
            return []

    decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=_DeterministicMilestoneLLM(milestones=[m1, m2], resource_id="r1"),
        knowledge_base=_FakeKnowledgeBasePort([]),
        grounded_resource_discovery=_CountingGroundedPort(),  # type: ignore[arg-type]
        user_id=user_id,
        goal_id=goal.id,
        roadmap_id=roadmap.id,
    )

    fake_now = [500.0]
    with caplog.at_level("INFO"):
        prefetched = await decomposer._prefetch_resources_for_milestones(
            [m1, m2],
            goal_title=goal.title,
            budget_seconds=1.5,  # Below default ai_grounded_min_remaining_to_dispatch_seconds (2.0s)
            clock_now_fn=lambda: fake_now[0],
        )

    assert dispatched == [], "Must NOT dispatch upstream grounded query when remaining < 2.0s"
    assert prefetched[m1.id] == []
    assert prefetched[m2.id] == []
    prefetch_logs = [rec for rec in caplog.records if rec.msg == "milestone_prefetch_completed"]
    assert len(prefetch_logs) == 1
    assert getattr(prefetch_logs[0], "budget_exhausted", False) is True
    assert getattr(prefetch_logs[0], "tier2_dispatched", -1) == 0
    assert getattr(prefetch_logs[0], "tier2_skipped_budget", 0) >= 2


@pytest.mark.asyncio
async def test_prefetch_deficit_priority_ordering_on_20_milestones_selects_most_starved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "ai_grounded_resource_max_calls_per_job", 3)
    now = datetime(2026, 6, 1, 8, 0, tzinfo=UTC)
    roadmap_id = uuid4()
    milestones: list[Milestone] = []
    kb_count_by_concept: dict[str, int] = {}

    # 20 milestones:
    # M1..M15: 2 Tier 1 resources, 120m effort
    # M16: 1 Tier 1 resource, 180m effort
    # M17: 0 Tier 1 resources, 90m effort
    # M18: 0 Tier 1 resources, 240m effort  -> tied with M17/M19: the earlier milestone goes first
    # M19: 0 Tier 1 resources, 180m effort
    # M20: 1 Tier 1 resource, 300m effort
    effort_overrides = {16: 180, 17: 90, 18: 240, 19: 180, 20: 300}
    tier1_counts = {16: 1, 17: 0, 18: 0, 19: 0, 20: 1}
    for seq in range(1, 21):
        concept = f"niche-topic-{seq:02d}"
        kb_count_by_concept[concept] = tier1_counts.get(seq, 2)
        milestones.append(
            Milestone(
                id=uuid4(),
                roadmap_id=roadmap_id,
                title=f"Chuyên đề đặc thù #{seq:02d}",
                description=f"Mô tả chuyên đề {seq}",
                sequence_order=seq,
                learning_outcomes=(f"M{seq}-O1: Hoàn thành chuyên đề {seq}",),
                completion_criteria="Đạt chuẩn",
                estimated_effort_minutes=effort_overrides.get(seq, 120),
                required_concepts=(concept,),
                unverified_concepts=(),
                status=MilestoneStatus.APPROVED,
                created_at=now,
                updated_at=now,
            )
        )

    class _PerConceptKB:
        async def get_learning_resources_and_guidance(
            self,
            *,
            query: str | None = None,
            concept_ids: list[str] | None = None,
            limit: int = 8,
        ) -> list[LearningResource]:
            del query, limit
            cid = (concept_ids or [""])[0]
            cnt = kb_count_by_concept.get(cid, 0)
            return [
                LearningResource(
                    resource_id=f"kb_{cid}_{i}",
                    title=f"KB {cid} #{i}",
                    url=f"https://docs.example.org/{cid}/{i}",
                    type="DOCS",
                )
                for i in range(cnt)
            ]

    dispatched_titles: list[str] = []

    class _RecordingGroundedPort:
        async def discover_for_milestone(
            self,
            *,
            goal_title: str,
            milestone_title: str,
            concepts: Sequence[str],
            limit: int = 6,
        ) -> list[LearningResource]:
            del goal_title, concepts, limit
            dispatched_titles.append(milestone_title)
            return [
                LearningResource(
                    resource_id=f"grounded_{milestone_title[-2:]}",
                    title=f"Grounded for {milestone_title}",
                    url=f"https://verified.example.org/{milestone_title[-2:]}",
                    type="TUTORIAL",
                )
            ]

    decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=_DeterministicMilestoneLLM(milestones=milestones, resource_id="kb"),
        knowledge_base=_PerConceptKB(),  # type: ignore[arg-type]
        grounded_resource_discovery=_RecordingGroundedPort(),  # type: ignore[arg-type]
        max_concurrency=6,
    )

    with patch(
        "src.planning.application.services.milestone_scoped_decomposer.discover_curated_official_resources",
        return_value=[],
    ):
        prefetched = await decomposer._prefetch_resources_for_milestones(
            milestones,
            goal_title="20-milestone niche curriculum",
            budget_seconds=5.0,
        )

    # Default max_calls_per_job = 3 -> MUST pick M17, M18, M19 (0 resources, earliest first) — NOT M1..M3!
    assert dispatched_titles == [
        "Chuyên đề đặc thù #17",
        "Chuyên đề đặc thù #18",
        "Chuyên đề đặc thù #19",
    ]
    assert len(prefetched[milestones[17].id]) == 1
    assert len(prefetched[milestones[18].id]) == 1
    assert len(prefetched[milestones[16].id]) == 1
    assert len(prefetched[milestones[0].id]) == 2  # M1 kept its 2 Tier 1 resources without Tier 2


@pytest.mark.asyncio
async def test_run_dynamic_subjob_pool_stops_dispatching_on_exhausted_budget_clock() -> None:
    from src.planning.application.services.milestone_scoped_decomposer import (
        JobBudgetClock,
        run_dynamic_subjob_pool,
    )
    from src.shared_kernel.application.llm_port import PipelineBudgetExhaustedError

    fake_now = [100.0]
    clock = JobBudgetClock(
        job_started_at=100.0,
        total_budget_seconds=20.0,
        finalize_reserve_seconds=6.0,
        now_fn=lambda: fake_now[0],
    )
    executed: list[int] = []

    async def _run_one(item: int) -> int:
        executed.append(item)
        # First item consumes remaining AI budget (20 - 6 = 14s)
        fake_now[0] += 15.0
        return item * 10

    results = await run_dynamic_subjob_pool(
        items=[1, 2, 3, 4],
        worker_count=1,
        run_one=_run_one,
        budget_clock=clock,
    )
    assert executed == [1]
    assert results[0] == 10
    assert all(isinstance(r, PipelineBudgetExhaustedError) for r in results[1:])
