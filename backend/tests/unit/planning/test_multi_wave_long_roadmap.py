"""Unit tests for Adaptive Multi-Wave Long Roadmap Decomposition, Checkpoint Stability & Quota Heartbeat."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace, TracebackType
from typing import Any
from uuid import UUID

import pytest
import structlog.testing
from uuid6 import uuid7

from src.account.infrastructure.adapters.quota_facade_adapter import QuotaFacadeAdapter
from src.account.infrastructure.orm.user_orm import AIQuotaORM, AIQuotaReservationORM
from src.account.public_api import AvailabilitySnapshotDTO, LearnerProfileDTO, UserSnapshotDTO
from src.planning.application.ports.milestone_checkpoint_port import (
    InMemoryMilestoneCheckpointStore,
)
from src.planning.application.ports.sse_job_port import DEFAULT_SSE_STREAM_TIMEOUT_SECONDS
from src.planning.application.services.milestone_scoped_decomposer import (
    MilestoneDecompositionTimeoutError,
    MilestoneScopedTaskDecomposer,
    MilestoneSubjobProgress,
    calculate_multi_wave_pipeline_budget,
    compute_decomposition_context_fingerprint,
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
from src.shared_kernel.config import Settings
from src.shared_kernel.domain.base import generate_uuid7
from src.shared_kernel.infrastructure.sse.job_store import InMemorySseJobStore

# ---------------------------------------------------------------------------
# Deterministic Fakes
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

    async def discard_existing_drafts(self, roadmap_id: UUID, now: datetime) -> int:
        del roadmap_id, now
        return 0

    async def save(self, proposal: ScheduleProposal) -> ScheduleProposal:
        self.saved.append(proposal)
        return proposal

    async def get_latest_for_roadmap(self, roadmap_id: UUID) -> ScheduleProposal | None:
        del roadmap_id
        return self.saved[-1] if self.saved else None


class _FakeAvailabilityPort:
    def __init__(self, config: AvailabilityConfigurationDTO) -> None:
        self._config = config

    async def get_availability_config(self, user_id: UUID) -> AvailabilityConfigurationDTO:
        del user_id
        return self._config

    async def get_active_availability(self, user_id: UUID) -> AvailabilitySnapshotDTO:
        return AvailabilitySnapshotDTO(
            user_id=user_id,
            mode=self._config.mode,
            daily_cap_minutes=self._config.default_daily_quota_minutes,
            weekly_capacity_minutes=self._config.default_daily_quota_minutes * 7,
        )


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
            tier="PRO",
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
        del roadmap_ids, roadmap_target_dates
        return []


class _FakeKnowledgeBasePort:
    def __init__(self, resources: Sequence[LearningResource]) -> None:
        self._resources = list(resources)

    async def get_learning_resources_and_guidance(
        self,
        *,
        query: str | None = None,
        concept_ids: list[str] | None = None,
        limit: int = 6,
    ) -> list[LearningResource]:
        del query, concept_ids
        return self._resources[:limit]


class _RecordingQuotaFacade:
    def __init__(self) -> None:
        self.reserved: list[tuple[UUID, str, int]] = []
        self.committed: list[tuple[UUID, int, int, str]] = []
        self.released: list[tuple[UUID, str]] = []
        self.extended: list[tuple[UUID, int]] = []
        self.attempt_logs: list[dict[str, Any]] = []

    async def check_quota_available(self, user_id: UUID, min_credits: int = 1) -> bool:
        del user_id, min_credits
        return True

    async def reserve_quota(
        self,
        user_id: UUID,
        operation_type: str = "ROADMAP_GEN",
        cost: int = 1,
        ttl_seconds: int = 120,
    ) -> UUID:
        del user_id, cost
        res_id = generate_uuid7()
        self.reserved.append((res_id, operation_type, ttl_seconds))
        return res_id

    async def commit_reservation(
        self,
        reservation_id: UUID,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        model_name: str = "gemini-3.8-flash",
    ) -> None:
        self.committed.append((reservation_id, prompt_tokens, completion_tokens, model_name))

    async def release_reservation(self, reservation_id: UUID, reason: str = "RELEASED") -> None:
        self.released.append((reservation_id, reason))

    async def extend_reservation_ttl(
        self,
        reservation_id: UUID,
        *,
        ttl_seconds: int = 120,
    ) -> bool:
        self.extended.append((reservation_id, ttl_seconds))
        return True

    async def record_attempt_usage(self, **kwargs: Any) -> None:
        self.attempt_logs.append(dict(kwargs))


class _MultiWaveMockLLM:
    """Deterministic async mock LLM tracking concurrency, per-milestone calls, and simulated faults."""

    model_identifier = "gemini-3.8-flash-medium"
    last_model_used = "gemini-3.8-flash-medium"
    last_degraded_model_used = False

    def __init__(
        self,
        *,
        milestones: Sequence[Milestone],
        resource_id: str,
        delay_seconds: float = 0.015,
        timeout_sequences: set[int] | None = None,
    ) -> None:
        self._milestones = {str(m.id): m for m in milestones}
        self._resource_id = resource_id
        self._delay_seconds = delay_seconds
        self.timeout_sequences: set[int] = set(timeout_sequences or ())
        self.called_sequences: list[int] = []
        self.active_calls = 0
        self.peak_concurrency = 0
        self.prompt_tokens_by_sequence: dict[int, int] = {}

    def resolve_model_for_thinking_level(self, thinking_level: str) -> str:
        return f"gemini-3.8-flash-{thinking_level.lower()}"

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: dict[str, Any],
        model_name: str | None = None,
        timeout_seconds: float | None = None,
        tools: Sequence[LLMToolDeclarationDTO] | None = None,
        tool_executor: LLMToolExecutor | None = None,
        max_tool_calls: int = 0,
        thinking_level: str | None = None,
    ) -> LLMGenerationResult:
        del system_prompt, response_schema, model_name, timeout_seconds, tools, tool_executor
        del max_tool_calls, thinking_level
        target_ms: Milestone | None = None
        for mid_str, ms in self._milestones.items():
            if f"MILESTONE_IDS: [{mid_str}]" in user_prompt:
                target_ms = ms
                break
        assert target_ms is not None, "Prompt must specify target MILESTONE_IDS"

        self.active_calls += 1
        self.peak_concurrency = max(self.peak_concurrency, self.active_calls)
        try:
            self.called_sequences.append(target_ms.sequence_order)
            await asyncio.sleep(self._delay_seconds)
            if target_ms.sequence_order in self.timeout_sequences:
                raise TimeoutError(
                    f"Simulated LLM timeout on milestone #{target_ms.sequence_order}"
                )

            seq = target_ms.sequence_order
            outcome_id = f"M{seq}-O1"
            concept_id = target_ms.required_concepts[0]
            prompt_tokens = 120
            self.prompt_tokens_by_sequence[seq] = prompt_tokens
            return LLMGenerationResult(
                payload={
                    "tasks": [
                        {
                            "task_id": f"m{seq}_t1",
                            "milestone_id": str(target_ms.id),
                            "title": f"Nghiên cứu lý thuyết cột mốc #{seq}",
                            "description": f"Đọc tài liệu cốt lõi cho cột mốc #{seq} và lập sơ đồ tóm tắt kiến thức.",
                            "learning_objective": f"Phân tích được cơ chế cốt lõi và đánh đổi kỹ thuật của chủ đề cột mốc #{seq}.",
                            "completion_criteria": f"Viết hoàn chỉnh 1 tài liệu tóm tắt Markdown >= 300 từ kèm 3 ví dụ minh họa cho cột mốc #{seq}.",
                            "task_type": "THEORY",
                            "estimated_minutes": 60,
                            "covered_outcome_ids": [outcome_id],
                            "concept_ids": [concept_id],
                            "resource_ids": [self._resource_id],
                        },
                        {
                            "task_id": f"m{seq}_t2",
                            "milestone_id": str(target_ms.id),
                            "title": f"Thực hành bài tập cột mốc #{seq}",
                            "description": f"Triển khai mã nguồn thực tế và tự kiểm chứng cho cột mốc #{seq}.",
                            "learning_objective": f"Xây dựng và kiểm thử thành công mô-đun thực hành cho chủ đề cột mốc #{seq}.",
                            "completion_criteria": f"Chạy vượt qua 100% bộ unit test gồm ít nhất 5 test case cho bài thực hành cột mốc #{seq}.",
                            "task_type": "PRACTICE",
                            "estimated_minutes": 60,
                            "covered_outcome_ids": [outcome_id],
                            "concept_ids": [concept_id],
                            "resource_ids": [self._resource_id],
                            "prerequisite_ids": [f"m{seq}_t1"],
                        },
                    ],
                    "dependencies": [
                        {
                            "predecessor_id": f"m{seq}_t1",
                            "successor_id": f"m{seq}_t2",
                            "is_mandatory": True,
                        }
                    ],
                },
                prompt_tokens=prompt_tokens,
                output_tokens=140,
                thinking_tokens=20,
                model_id="gemini-3.8-flash-medium",
            )
        finally:
            self.active_calls -= 1

    async def stream_structured(self, **kwargs: Any) -> AsyncIterator[str]:
        del kwargs
        yield "{}"


class _MockResult:
    def __init__(self, item: Any) -> None:
        self._item = item

    def scalar_one_or_none(self) -> Any | None:
        return self._item


class _MockQuotaSession:
    def __init__(self, reservation: AIQuotaReservationORM | None, quota: AIQuotaORM | None) -> None:
        self.reservation = reservation
        self.quota = quota
        self.flush_count = 0
        self.executed_sql: list[str] = []

    def add(self, item: Any) -> None:
        del item

    async def flush(self) -> None:
        self.flush_count += 1

    async def execute(self, stmt: Any, params: dict[str, Any] | None = None) -> _MockResult:
        del params
        sql = str(stmt).upper()
        self.executed_sql.append(sql)
        if "AI_QUOTA_RESERVATIONS" in sql:
            return _MockResult(self.reservation)
        if "AI_QUOTAS" in sql:
            return _MockResult(self.quota)
        return _MockResult(None)


def _make_n_milestone_fixture(
    count: int,
) -> tuple[UUID, Goal, Roadmap, list[Milestone], AvailabilityConfigurationDTO, LearningResource]:
    now = datetime(2026, 11, 28, 6, 0, tzinfo=UTC)
    user_id = generate_uuid7()
    goal_id = generate_uuid7()
    roadmap_id = generate_uuid7()
    start_date = date(2026, 12, 1)
    # Give ample days (count * 5 days) with 180 min/day so deterministic scheduling succeeds cleanly
    target_date = start_date + timedelta(days=max(30, count * 5))

    goal = Goal(
        id=goal_id,
        user_id=user_id,
        title=f"Lộ trình chuyên sâu {count} cột mốc",
        raw_description="Xây dựng năng lực hệ thống phân tán từ cơ bản đến production.",
        prior_knowledge_level="INTERMEDIATE",
        clarification_context="Đã nắm nền tảng Python và PostgreSQL.",
        created_at=now,
        updated_at=now,
    )
    roadmap = Roadmap(
        id=roadmap_id,
        goal_id=goal_id,
        user_id=user_id,
        title=f"Mastery Roadmap ({count} milestones)",
        description="Kế hoạch dài hạn nhiều wave.",
        status=RoadmapStatus.INITIALIZED,
        start_date=start_date,
        target_date=target_date,
        created_at=now,
        updated_at=now,
    )
    milestones: list[Milestone] = []
    for seq in range(1, count + 1):
        prereqs = (milestones[-1].id,) if milestones else ()
        milestones.append(
            Milestone(
                id=generate_uuid7(),
                roadmap_id=roadmap_id,
                title=f"Cột mốc {seq}: Chủ đề chuyên sâu {seq}",
                description=f"Nắm vững kiến thức và thực hành trọng tâm của cột mốc {seq}.",
                sequence_order=seq,
                learning_outcomes=(f"M{seq}-O1: Triển khai thành công bài toán cột mốc {seq}",),
                completion_criteria=f"Hoàn thành bài kiểm chứng thực hành cột mốc {seq}",
                estimated_effort_minutes=120,
                required_concepts=(f"concept-{seq}",),
                prerequisite_milestone_ids=prereqs,
                status=MilestoneStatus.APPROVED,
                created_at=now,
                updated_at=now,
            )
        )

    avail = AvailabilityConfigurationDTO(mode="MODE_A", default_daily_quota_minutes=180)
    resource = LearningResource(
        resource_id=compute_deterministic_resource_id(
            url="https://docs.python.org/3/",
            title="Python Official Documentation",
        ),
        title="Python Official Documentation",
        url="https://docs.python.org/3/",
        type="DOCS",
        description="Official technical reference.",
    )
    return user_id, goal, roadmap, milestones, avail, resource


# ---------------------------------------------------------------------------
# 1. Pure Multi-Wave Budget Formula & Config Defaults
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("milestone_count", "expected_budget"),
    [
        (0, 60.0),
        (1, 60.0),
        (6, 60.0),
        (7, 102.0),
        (12, 102.0),
        (16, 144.0),
        (25, 228.0),
        (40, 300.0),
    ],
)
def test_calculate_multi_wave_pipeline_budget_scales_linearly_to_cap(
    milestone_count: int,
    expected_budget: float,
) -> None:
    budget = calculate_multi_wave_pipeline_budget(
        milestone_count,
        concurrency=6,
        base_budget_seconds=60.0,
        extra_seconds_per_wave=42.0,
        max_budget_seconds=300.0,
    )
    assert budget == pytest.approx(expected_budget)


def test_multi_wave_config_defaults_and_sse_stream_timeout() -> None:
    cfg = Settings(_env_file=None)
    assert cfg.ai_max_concurrent_llm_requests == 12
    assert cfg.ai_decomposer_max_concurrency == 12
    assert cfg.ai_pipeline_budget_concurrency == 6
    assert cfg.ai_hard_timeout_seconds == 60.0
    assert cfg.ai_sse_pipeline_timeout_seconds == 60.0
    assert cfg.ai_multi_wave_extra_seconds_per_wave == 42.0
    assert cfg.ai_multi_wave_max_pipeline_timeout_seconds == 300.0
    assert DEFAULT_SSE_STREAM_TIMEOUT_SECONDS == 330.0

    with pytest.raises(ValueError, match="ai_multi_wave_max_pipeline_timeout_seconds"):
        Settings(
            _env_file=None,
            ai_hard_timeout_seconds=70.0,
            ai_sse_pipeline_timeout_seconds=70.0,
            ai_multi_wave_max_pipeline_timeout_seconds=60.0,
        )


# ---------------------------------------------------------------------------
# 2. 16-Milestone 3-Wave Budget (12 parallel slots) + Dynamic TTL & Heartbeat
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_16_milestone_three_wave_completes_with_dynamic_ttl_and_quota_heartbeat() -> None:
    user_id, goal, roadmap, milestones, avail, resource = _make_n_milestone_fixture(16)
    llm = _MultiWaveMockLLM(
        milestones=milestones,
        resource_id=resource.resource_id,
        delay_seconds=0.015,
    )
    quota = _RecordingQuotaFacade()
    proposal_repo = _FakeProposalRepo()
    sse_store = InMemorySseJobStore()
    checkpoint_store = InMemoryMilestoneCheckpointStore(durable=True)
    uow = _FakeUoW()

    executor = ExecuteScheduleProposalGenerationUseCase(
        goal_repo=_FakeGoalRepo(goal),
        roadmap_repo=_FakeRoadmapRepo(roadmap),
        milestone_repo=_FakeMilestoneRepo(milestones),
        proposal_repo=proposal_repo,
        availability_query_port=_FakeAvailabilityPort(avail),  # type: ignore[arg-type]
        learner_profile_port=_FakeLearnerProfilePort(user_id),
        execution_sync_port=_FakeExecSyncPort(),  # type: ignore[arg-type]
        quota_facade=quota,  # type: ignore[arg-type]
        llm_provider=llm,  # type: ignore[arg-type]
        sse_job_store=sse_store,
        uow=uow,  # type: ignore[arg-type]
        enable_tier3_judge=False,
        knowledge_base=_FakeKnowledgeBasePort([resource]),  # type: ignore[arg-type]
        user_query_port=_FakeUserQueryPort(user_id),  # type: ignore[arg-type]
        checkpoint_store=checkpoint_store,
        heartbeat_min_interval_seconds=20.0,
    )

    initiator = InitiateScheduleProposalGenerationUseCase(
        roadmap_repo=_FakeRoadmapRepo(roadmap),
        milestone_repo=_FakeMilestoneRepo(milestones),
        quota_facade=quota,  # type: ignore[arg-type]
        sse_job_store=sse_store,
        uow=uow,  # type: ignore[arg-type]
        executor=executor,
        goal_repo=_FakeGoalRepo(goal),
        proposal_repo=proposal_repo,
        availability_query_port=_FakeAvailabilityPort(avail),  # type: ignore[arg-type]
        execution_sync_port=_FakeExecSyncPort(),  # type: ignore[arg-type]
        user_query_port=_FakeUserQueryPort(user_id),  # type: ignore[arg-type]
    )

    ticket = await initiator.execute(
        user_id=user_id,
        roadmap_id=roadmap.id,
        idempotency_key="multi-wave-16-ms-run",
        run_inline=True,
    )

    assert ticket.status == "COMPLETED"
    # 16 milestones -> 3 waves -> budget 144s -> initial_ttl = min(360, max(120, 144 + 60)) = 204s
    assert len(quota.reserved) == 1
    reserved_id, op_type, initial_ttl = quota.reserved[0]
    assert op_type == "SCHEDULE_PROPOSAL_GEN"
    assert initial_ttl == 204

    # Parallelism reaches the 12-slot cap; the TTL above keeps the 6-wide NFR-PERF-001 waves
    assert llm.peak_concurrency == 12
    assert sorted(llm.called_sequences) == list(range(1, 17))

    # Quota heartbeat fired (and throttled so it did not spam 16 DB writes within <1s)
    assert len(quota.extended) == 1
    assert quota.extended[0] == (reserved_id, 120)

    # Proposal saved as DRAFT with 32 tasks (2 per milestone) and quota committed once
    assert len(proposal_repo.saved) == 1
    saved = proposal_repo.saved[0]
    assert saved.status == ScheduleProposalStatus.DRAFT
    assert len(saved.proposal_data["tasks"]) == 32
    assert len(quota.committed) == 1
    assert quota.committed[0][0] == reserved_id
    assert quota.released == []

    job = await sse_store.get_job_for_user(job_id=ticket.job_id, user_id=user_id)
    progress_events = [
        ev
        for ev in job.events
        if ev.event == "chunk" and ev.data.get("stage") == "DECOMPOSING_MILESTONES"
    ]
    assert len(progress_events) == 16
    assert all(ev.data.get("from_checkpoint") is False for ev in progress_events)


# ---------------------------------------------------------------------------
# 3. Partial Failure at Milestone #7 -> Resume 6/6 Checkpoint Hits (0 LLM Calls, 0 Prompt Tokens)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_12_milestone_interrupted_at_m7_resumes_6_of_6_from_checkpoint_zero_tokens() -> None:
    user_id, goal, roadmap, milestones, avail, resource = _make_n_milestone_fixture(12)
    # Wave 1 (#1..#6) succeeds; Wave 2 (#7..#12) fails starting at #7
    llm = _MultiWaveMockLLM(
        milestones=milestones,
        resource_id=resource.resource_id,
        delay_seconds=0.01,
        timeout_sequences={7, 8, 9, 10, 11, 12},
    )
    quota = _RecordingQuotaFacade()
    proposal_repo = _FakeProposalRepo()
    sse_store = InMemorySseJobStore()
    checkpoint_store = InMemoryMilestoneCheckpointStore(durable=True)

    executor = ExecuteScheduleProposalGenerationUseCase(
        goal_repo=_FakeGoalRepo(goal),
        roadmap_repo=_FakeRoadmapRepo(roadmap),
        milestone_repo=_FakeMilestoneRepo(milestones),
        proposal_repo=proposal_repo,
        availability_query_port=_FakeAvailabilityPort(avail),  # type: ignore[arg-type]
        learner_profile_port=_FakeLearnerProfilePort(user_id),
        execution_sync_port=_FakeExecSyncPort(),  # type: ignore[arg-type]
        quota_facade=quota,  # type: ignore[arg-type]
        llm_provider=llm,  # type: ignore[arg-type]
        sse_job_store=sse_store,
        uow=_FakeUoW(),  # type: ignore[arg-type]
        enable_tier3_judge=False,
        knowledge_base=_FakeKnowledgeBasePort([resource]),  # type: ignore[arg-type]
        user_query_port=_FakeUserQueryPort(user_id),  # type: ignore[arg-type]
        checkpoint_store=checkpoint_store,
    )

    # --- Run 1: #1..#6 complete & checkpointed; #7..#12 timeout ---
    job_1_id = generate_uuid7()
    res_1_id = generate_uuid7()
    await sse_store.create_job(
        job_id=job_1_id,
        user_id=user_id,
        roadmap_id=roadmap.id,
        reservation_id=res_1_id,
        job_type="SCHEDULE_PROPOSAL_GEN",
        operation=f"SCHEDULE_PROPOSAL_GEN:{roadmap.id}",
    )

    with pytest.raises(MilestoneDecompositionTimeoutError) as exc_info:
        await executor.execute(
            job_id=job_1_id,
            user_id=user_id,
            roadmap_id=roadmap.id,
            reservation_id=res_1_id,
            decomposer_architecture_mode="milestone_scoped",
        )

    assert exc_info.value.completed_milestones == 6
    assert exc_info.value.total_milestones == 12
    assert exc_info.value.failed_milestone_sequence == 7
    assert exc_info.value.resumable is True

    job_1 = await sse_store.get_job_for_user(job_id=job_1_id, user_id=user_id)
    failed_events = [ev for ev in job_1.events if ev.event == "failed"]
    assert len(failed_events) == 1
    failed_payload = failed_events[0].data
    assert failed_payload["resumable"] is True
    assert failed_payload["completed_milestones"] == 6
    assert failed_payload["total_milestones"] == 12
    assert failed_payload["failed_milestone_sequence"] == 7
    assert failed_payload["recommended_action"] == "RETRY_WITH_NEW_IDEMPOTENCY_KEY"
    assert quota.released == [(res_1_id, "AI_GATEWAY_TIMEOUT")]
    assert quota.committed == []

    # --- Run 2 (Resume): #1..#6 hit checkpoint (0 LLM calls, 0 prompt tokens), #7..#12 fresh ---
    llm.called_sequences.clear()
    llm.prompt_tokens_by_sequence.clear()
    llm.timeout_sequences.clear()
    quota.attempt_logs.clear()

    job_2_id = generate_uuid7()
    res_2_id = generate_uuid7()
    await sse_store.create_job(
        job_id=job_2_id,
        user_id=user_id,
        roadmap_id=roadmap.id,
        reservation_id=res_2_id,
        job_type="SCHEDULE_PROPOSAL_GEN",
        operation=f"SCHEDULE_PROPOSAL_GEN:{roadmap.id}",
    )

    saved_proposal = await executor.execute(
        job_id=job_2_id,
        user_id=user_id,
        roadmap_id=roadmap.id,
        reservation_id=res_2_id,
        decomposer_architecture_mode="milestone_scoped",
    )

    assert saved_proposal.status == ScheduleProposalStatus.DRAFT
    assert len(saved_proposal.proposal_data["tasks"]) == 24
    # Only milestones #7..#12 called LLM on resume
    assert sorted(llm.called_sequences) == [7, 8, 9, 10, 11, 12]
    assert set(llm.prompt_tokens_by_sequence.keys()) == {7, 8, 9, 10, 11, 12}

    # Verify 6 cache-hit attempt logs recorded with 0 prompt tokens
    cache_logs = [log for log in quota.attempt_logs if log.get("usage_source") == "CACHE"]
    assert len(cache_logs) == 6
    assert all(log.get("prompt_tokens") == 0 for log in cache_logs)

    # Committed prompt tokens cover ONLY the 6 freshly generated milestones (6 * 120 = 720)
    assert len(quota.committed) == 1
    committed_res_id, committed_prompt_tokens, _, _ = quota.committed[0]
    assert committed_res_id == res_2_id
    assert committed_prompt_tokens == 6 * 120

    # Progress events emitted for all 12 milestones (6 from_checkpoint=True, 6 from_checkpoint=False)
    job_2 = await sse_store.get_job_for_user(job_id=job_2_id, user_id=user_id)
    resume_progress = [
        ev
        for ev in job_2.events
        if ev.event == "chunk" and ev.data.get("stage") == "DECOMPOSING_MILESTONES"
    ]
    assert len(resume_progress) == 12
    assert sum(1 for ev in resume_progress if ev.data.get("from_checkpoint") is True) == 6
    assert sum(1 for ev in resume_progress if ev.data.get("from_checkpoint") is False) == 6


@pytest.mark.asyncio
async def test_decomposer_explicit_pipeline_timeout_override_allows_fast_timeout_testing() -> None:
    user_id, goal, roadmap, milestones, avail, resource = _make_n_milestone_fixture(8)
    llm = _MultiWaveMockLLM(
        milestones=milestones,
        resource_id=resource.resource_id,
        delay_seconds=0.05,
    )
    progress_seen: list[MilestoneSubjobProgress] = []
    decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=llm,  # type: ignore[arg-type]
        knowledge_base=_FakeKnowledgeBasePort([resource]),  # type: ignore[arg-type]
        user_id=user_id,
        goal_id=goal.id,
        roadmap_id=roadmap.id,
        max_concurrency=6,
    )

    # Explicit tiny pipeline_timeout_seconds triggers immediate finalization-reserve TimeoutError
    with pytest.raises(MilestoneDecompositionTimeoutError):
        await decomposer.decompose_and_validate(
            goal=goal,
            roadmap=roadmap,
            milestones=milestones,
            availability=avail,
            learner_profile=_FakeLearnerProfilePort(user_id),
            on_progress_callback=progress_seen.append,
            pipeline_timeout_seconds=0.1,
        )
    assert progress_seen == []


# ---------------------------------------------------------------------------
# 4. Checkpoint Fingerprint Invariance Against Volatile Live URL Probe Flags
# ---------------------------------------------------------------------------


def test_fingerprint_is_invariant_to_live_url_probe_volatile_fields() -> None:
    user_id, goal, roadmap, milestones, avail, _ = _make_n_milestone_fixture(3)
    m1 = milestones[0]
    profile = LearnerProfileDTO(user_id=user_id, opt_session_minutes=60, estimation_bias_beta=1.0)

    dict_resources_live_ok = [
        {
            "id": "res-pg-mvcc",
            "url": "https://www.postgresql.org/docs/current/mvcc.html",
            "title": "PostgreSQL MVCC",
            "resource_type": "DOCS",
            "is_reachable": True,
            "verified_live": True,
            "http_status": 200,
            "checked_at": "2026-11-28T06:00:00Z",
        }
    ]
    dict_resources_probe_jitter = [
        {
            "id": "res-pg-mvcc",
            "url": "https://www.postgresql.org/docs/current/mvcc.html",
            "title": "PostgreSQL MVCC",
            "resource_type": "DOCS",
            "is_reachable": False,
            "verified_live": False,
            "http_status": 504,
            "checked_at": "2026-11-28T06:05:12Z",
        }
    ]
    obj_resource_variant = [
        SimpleNamespace(
            resource_id="res-pg-mvcc",
            url="https://www.postgresql.org/docs/current/mvcc.html",
            title="PostgreSQL MVCC",
            type="DOCS",
            is_reachable=None,
            verified_live=False,
            http_status=429,
            checked_at="2026-11-28T07:00:00Z",
        )
    ]
    dict_resources_static_changed = [
        {
            "id": "res-pg-mvcc",
            "url": "https://www.postgresql.org/docs/current/transaction-iso.html",
            "title": "PostgreSQL MVCC",
            "resource_type": "DOCS",
            "is_reachable": True,
            "verified_live": True,
            "http_status": 200,
            "checked_at": "2026-11-28T06:00:00Z",
        }
    ]

    fp_live_ok = compute_decomposition_context_fingerprint(
        milestone=m1,
        all_milestones=milestones,
        target_date=roadmap.target_date,
        start_date=roadmap.start_date,
        learner_profile=profile,
        prior_knowledge_level=goal.prior_knowledge_level,
        clarification_context=goal.clarification_context,
        availability=avail,
        prefetched_resources=dict_resources_live_ok,
        prompt_checksum="abc123",
        model_name="gemini-3.8-flash-medium",
    )
    fp_probe_jitter = compute_decomposition_context_fingerprint(
        milestone=m1,
        all_milestones=milestones,
        target_date=roadmap.target_date,
        start_date=roadmap.start_date,
        learner_profile=profile,
        prior_knowledge_level=goal.prior_knowledge_level,
        clarification_context=goal.clarification_context,
        availability=avail,
        prefetched_resources=dict_resources_probe_jitter,
        prompt_checksum="abc123",
        model_name="gemini-3.8-flash-medium",
    )
    fp_obj_variant = compute_decomposition_context_fingerprint(
        milestone=m1,
        all_milestones=milestones,
        target_date=roadmap.target_date,
        start_date=roadmap.start_date,
        learner_profile=profile,
        prior_knowledge_level=goal.prior_knowledge_level,
        clarification_context=goal.clarification_context,
        availability=avail,
        prefetched_resources=obj_resource_variant,
        prompt_checksum="abc123",
        model_name="gemini-3.8-flash-medium",
    )
    fp_static_changed = compute_decomposition_context_fingerprint(
        milestone=m1,
        all_milestones=milestones,
        target_date=roadmap.target_date,
        start_date=roadmap.start_date,
        learner_profile=profile,
        prior_knowledge_level=goal.prior_knowledge_level,
        clarification_context=goal.clarification_context,
        availability=avail,
        prefetched_resources=dict_resources_static_changed,
        prompt_checksum="abc123",
        model_name="gemini-3.8-flash-medium",
    )

    assert fp_live_ok == fp_probe_jitter
    assert fp_live_ok == fp_obj_variant
    # Checkpoint v2: volatile prefetched_resources (Tier 2 search URLs) do NOT alter the hash!
    assert fp_live_ok == fp_static_changed

    # Stable learner KnowledgeSource mutations / deletions MUST invalidate the v2 fingerprint
    from src.planning.domain.models.knowledge_source import (
        KnowledgeIngestionStatus,
        KnowledgeSource,
        KnowledgeSourceType,
    )

    now = datetime(2026, 11, 28, 6, 0, tzinfo=UTC)
    src_id = uuid7()
    ks_v1 = KnowledgeSource(
        id=src_id,
        user_id=user_id,
        goal_id=goal.id,
        source_type=KnowledgeSourceType.PDF,
        title="PostgreSQL Internals Notes",
        source_uri="https://docs.example.org/pg-v1.pdf",
        content_hash="sha256-aaa111",
        ingestion_status=KnowledgeIngestionStatus.INDEXED,
        chunk_count=12,
        provenance_metadata={},
        error_detail=None,
        created_at=now,
        updated_at=now,
    )
    ks_modified = KnowledgeSource(
        id=src_id,
        user_id=user_id,
        goal_id=goal.id,
        source_type=KnowledgeSourceType.PDF,
        title="PostgreSQL Internals Notes (Revised)",
        source_uri="https://docs.example.org/pg-v1.pdf",
        content_hash="sha256-bbb222",
        ingestion_status=KnowledgeIngestionStatus.INDEXED,
        chunk_count=15,
        provenance_metadata={},
        error_detail=None,
        created_at=now,
        updated_at=now + timedelta(minutes=5),
    )
    fp_ks_v1 = compute_decomposition_context_fingerprint(
        milestone=m1,
        all_milestones=milestones,
        target_date=roadmap.target_date,
        start_date=roadmap.start_date,
        learner_profile=profile,
        prior_knowledge_level=goal.prior_knowledge_level,
        clarification_context=goal.clarification_context,
        availability=avail,
        knowledge_sources=[ks_v1],
        prompt_checksum="abc123",
        model_name="gemini-3.8-flash-medium",
    )
    fp_ks_modified = compute_decomposition_context_fingerprint(
        milestone=m1,
        all_milestones=milestones,
        target_date=roadmap.target_date,
        start_date=roadmap.start_date,
        learner_profile=profile,
        prior_knowledge_level=goal.prior_knowledge_level,
        clarification_context=goal.clarification_context,
        availability=avail,
        knowledge_sources=[ks_modified],
        prompt_checksum="abc123",
        model_name="gemini-3.8-flash-medium",
    )
    fp_ks_deleted = compute_decomposition_context_fingerprint(
        milestone=m1,
        all_milestones=milestones,
        target_date=roadmap.target_date,
        start_date=roadmap.start_date,
        learner_profile=profile,
        prior_knowledge_level=goal.prior_knowledge_level,
        clarification_context=goal.clarification_context,
        availability=avail,
        knowledge_sources=[],
        prompt_checksum="abc123",
        model_name="gemini-3.8-flash-medium",
    )
    assert fp_ks_v1 != fp_ks_modified
    assert fp_ks_v1 != fp_ks_deleted

    # In-place learner memory & concept mastery content mutations must invalidate fingerprint
    mem_id = uuid7()
    fp_mem_v1 = compute_decomposition_context_fingerprint(
        milestone=m1,
        all_milestones=milestones,
        target_date=roadmap.target_date,
        start_date=roadmap.start_date,
        learner_profile=profile,
        prior_knowledge_level=goal.prior_knowledge_level,
        clarification_context=goal.clarification_context,
        availability=avail,
        memory_items=[
            SimpleNamespace(
                id=mem_id,
                memory_key="study_pace",
                memory_value="Prefers 45-minute sessions with worked examples",
                status="CONFIRMED",
            )
        ],
        concept_masteries=[
            SimpleNamespace(
                concept_id="pg-mvcc",
                mastery_score=0.35,
                status="NEEDS_REINFORCEMENT",
            )
        ],
        prompt_checksum="abc123",
        model_name="gemini-3.8-flash-medium",
    )
    fp_mem_value_changed = compute_decomposition_context_fingerprint(
        milestone=m1,
        all_milestones=milestones,
        target_date=roadmap.target_date,
        start_date=roadmap.start_date,
        learner_profile=profile,
        prior_knowledge_level=goal.prior_knowledge_level,
        clarification_context=goal.clarification_context,
        availability=avail,
        memory_items=[
            SimpleNamespace(
                id=mem_id,
                memory_key="study_pace",
                memory_value="Prefers 90-minute deep-dive labs without intro theory",
                status="CONFIRMED",
            )
        ],
        concept_masteries=[
            SimpleNamespace(
                concept_id="pg-mvcc",
                mastery_score=0.35,
                status="NEEDS_REINFORCEMENT",
            )
        ],
        prompt_checksum="abc123",
        model_name="gemini-3.8-flash-medium",
    )
    fp_mastery_score_changed = compute_decomposition_context_fingerprint(
        milestone=m1,
        all_milestones=milestones,
        target_date=roadmap.target_date,
        start_date=roadmap.start_date,
        learner_profile=profile,
        prior_knowledge_level=goal.prior_knowledge_level,
        clarification_context=goal.clarification_context,
        availability=avail,
        memory_items=[
            SimpleNamespace(
                id=mem_id,
                memory_key="study_pace",
                memory_value="Prefers 45-minute sessions with worked examples",
                status="CONFIRMED",
            )
        ],
        concept_masteries=[
            SimpleNamespace(
                concept_id="pg-mvcc",
                mastery_score=0.92,
                status="MASTERED",
            )
        ],
        prompt_checksum="abc123",
        model_name="gemini-3.8-flash-medium",
    )
    assert fp_mem_v1 != fp_mem_value_changed
    assert fp_mem_v1 != fp_mastery_score_changed


# ---------------------------------------------------------------------------
# 5. QuotaFacadeAdapter.extend_reservation_ttl & Expired Commit Warning
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_quota_facade_extend_reservation_ttl_for_reserved_vs_terminal_states() -> None:
    user_id = uuid7()
    quota_id = uuid7()
    now = datetime.now(UTC)

    quota = AIQuotaORM(
        id=quota_id,
        user_id=user_id,
        free_credits_remaining=10,
        paid_credits_remaining=0,
        used_calls=0,
        reserved_calls=1,
        tokens_consumed=0,
        cycle_start=now,
        cycle_end=now + timedelta(days=30),
    )

    # Case 1: RESERVED reservation gets extended forward and flushed
    initial_expiry = now + timedelta(seconds=30)
    res_reserved = AIQuotaReservationORM(
        id=uuid7(),
        quota_id=quota_id,
        user_id=user_id,
        operation_type="SCHEDULE_PROPOSAL_GEN",
        status="RESERVED",
        tokens_reserved=1,
        expires_at=initial_expiry,
        created_at=now,
        resolved_at=None,
    )
    session_reserved = _MockQuotaSession(res_reserved, quota)
    adapter = QuotaFacadeAdapter(session_reserved)  # type: ignore[arg-type]

    extended = await adapter.extend_reservation_ttl(res_reserved.id, ttl_seconds=120)
    assert extended is True
    assert session_reserved.flush_count == 1
    assert res_reserved.expires_at > initial_expiry + timedelta(seconds=60)
    assert any("FOR UPDATE" in sql for sql in session_reserved.executed_sql)

    # Never shrinks an already-longer expiry
    far_expiry = datetime.now(UTC) + timedelta(seconds=360)
    res_reserved.expires_at = far_expiry
    extended_again = await adapter.extend_reservation_ttl(res_reserved.id, ttl_seconds=60)
    assert extended_again is True
    assert res_reserved.expires_at == far_expiry

    # Case 2: EXPIRED and COMMITTED reservations are rejected (return False)
    for terminal_status in ("EXPIRED", "COMMITTED", "RELEASED"):
        res_terminal = AIQuotaReservationORM(
            id=uuid7(),
            quota_id=quota_id,
            user_id=user_id,
            operation_type="SCHEDULE_PROPOSAL_GEN",
            status=terminal_status,
            tokens_reserved=1,
            expires_at=now + timedelta(seconds=30),
            created_at=now,
            resolved_at=now,
        )
        session_term = _MockQuotaSession(res_terminal, quota)
        adapter_term = QuotaFacadeAdapter(session_term)  # type: ignore[arg-type]
        assert await adapter_term.extend_reservation_ttl(res_terminal.id, ttl_seconds=120) is False
        assert session_term.flush_count == 0

    # Case 3: Missing reservation returns False
    session_missing = _MockQuotaSession(None, quota)
    adapter_missing = QuotaFacadeAdapter(session_missing)  # type: ignore[arg-type]
    assert await adapter_missing.extend_reservation_ttl(uuid7(), ttl_seconds=120) is False


@pytest.mark.asyncio
async def test_quota_facade_commit_logs_warning_when_reservation_already_expired() -> None:
    user_id = uuid7()
    quota_id = uuid7()
    now = datetime.now(UTC)
    res_expired = AIQuotaReservationORM(
        id=uuid7(),
        quota_id=quota_id,
        user_id=user_id,
        operation_type="SCHEDULE_PROPOSAL_GEN",
        status="EXPIRED",
        tokens_reserved=1,
        expires_at=now - timedelta(seconds=10),
        created_at=now - timedelta(seconds=130),
        resolved_at=now - timedelta(seconds=5),
    )
    session = _MockQuotaSession(res_expired, None)
    adapter = QuotaFacadeAdapter(session)  # type: ignore[arg-type]

    with structlog.testing.capture_logs() as captured:
        await adapter.commit_reservation(res_expired.id, prompt_tokens=100, completion_tokens=50)

    warning_logs = [
        log for log in captured if log.get("event") == "quota_reservation_expired_before_commit"
    ]
    assert len(warning_logs) == 1
    assert warning_logs[0]["log_level"] == "warning"
    assert warning_logs[0]["reservation_id"] == str(res_expired.id)
    assert warning_logs[0]["user_id"] == str(user_id)
    assert "email" not in warning_logs[0]


# ---------------------------------------------------------------------------
# 6. Stage 2: Checkpoint v2 Namespace, Lookup-Before-Prefetch & KnowledgeSource Invalidation
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_checkpoint_v2_resume_skips_prefetch_and_survives_tier2_search_recovery() -> None:
    from src.planning.application.services.milestone_scoped_decomposer import (
        compute_milestone_checkpoint_key,
    )
    from src.planning.domain.models.knowledge_source import (
        KnowledgeIngestionStatus,
        KnowledgeSource,
        KnowledgeSourceType,
    )

    user_id, goal, roadmap, milestones, avail, resource = _make_n_milestone_fixture(4)
    now = datetime(2026, 11, 28, 6, 0, tzinfo=UTC)
    learner_src = KnowledgeSource(
        id=uuid7(),
        user_id=user_id,
        goal_id=goal.id,
        source_type=KnowledgeSourceType.URL,
        title="Official Asyncio Reference",
        source_uri="https://docs.python.org/3/library/asyncio.html",
        content_hash="sha256-stable-doc-v1",
        ingestion_status=KnowledgeIngestionStatus.INDEXED,
        chunk_count=4,
        provenance_metadata={},
        error_detail=None,
        created_at=now,
        updated_at=now,
    )

    class _TrackingKB:
        def __init__(self) -> None:
            self.queried_concepts: list[tuple[str, ...]] = []

        async def get_learning_resources_and_guidance(
            self,
            *,
            query: str | None = None,
            concept_ids: list[str] | None = None,
            limit: int = 8,
        ) -> list[LearningResource]:
            del query, limit
            self.queried_concepts.append(tuple(concept_ids or ()))
            return [resource]

    class _FlakyTier2Grounded:
        def __init__(self) -> None:
            self.fail_mode = True
            self.called_titles: list[str] = []

        async def discover_for_milestone(
            self,
            *,
            goal_title: str,
            milestone_title: str,
            concepts: Sequence[str],
            limit: int = 6,
        ) -> list[LearningResource]:
            del goal_title, concepts, limit
            self.called_titles.append(milestone_title)
            if self.fail_mode:
                raise TimeoutError("Tier 2 search timed out on Run 1")
            return [
                LearningResource(
                    resource_id="grounded_recovered_1",
                    title="Recovered Grounded Guide",
                    url="https://fastapi.tiangolo.com/",
                    type="DOCS",
                )
            ]

    kb = _TrackingKB()
    tier2 = _FlakyTier2Grounded()
    checkpoint_store = InMemoryMilestoneCheckpointStore(durable=True)
    llm = _MultiWaveMockLLM(
        milestones=milestones,
        resource_id=resource.resource_id,
        delay_seconds=0.0,
        timeout_sequences={4},
    )
    decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=llm,  # type: ignore[arg-type]
        knowledge_base=kb,  # type: ignore[arg-type]
        grounded_resource_discovery=tier2,  # type: ignore[arg-type]
        enable_tier3_judge=False,
        user_id=user_id,
        goal_id=goal.id,
        roadmap_id=roadmap.id,
        max_concurrency=4,
        checkpoint_store=checkpoint_store,
    )
    profile = LearnerProfileDTO(
        user_id=user_id,
        opt_session_minutes=60,
        estimation_bias_beta=1.0,
        peak_productivity_slots={},
    )
    harness_inputs_v1 = SimpleNamespace(
        memory_items=(),
        concept_masteries=(),
        knowledge_chunks=(),
        knowledge_sources=(learner_src,),
    )

    # Run 1: Tier 2 times out; M1..M3 succeed & save v2 checkpoints with resource_snapshot; M4 times out LLM
    with pytest.raises(MilestoneDecompositionTimeoutError) as exc_info:
        await decomposer.decompose_and_validate(
            goal=goal,
            roadmap=roadmap,
            milestones=milestones,
            availability=avail,
            learner_profile=profile,
            harness_inputs=harness_inputs_v1,
            reference_date=roadmap.start_date,
        )
    assert exc_info.value.completed_milestones == 3
    assert len(checkpoint_store) == 3
    assert all(k.startswith("v2:") for k in checkpoint_store._store)
    for stored_payload in checkpoint_store._store.values():
        assert stored_payload["checkpoint_version"] == "v2"
        assert isinstance(stored_payload["resource_snapshot"], list)
        assert len(stored_payload["resource_snapshot"]) >= 1

    # Run 2 (Resume): Tier 2 RECOVERS and returns new grounded results!
    # Because Checkpoint v2 runs BEFORE prefetch and excludes volatile Tier 2 results:
    # - M1..M3 hit checkpoint with 0 prefetch (0 KB, 0 Tier 2) and 0 LLM calls!
    # - ONLY M4 runs prefetch & LLM!
    kb.queried_concepts.clear()
    tier2.called_titles.clear()
    tier2.fail_mode = False
    llm.called_sequences.clear()
    llm.timeout_sequences.clear()

    result = await decomposer.decompose_and_validate(
        goal=goal,
        roadmap=roadmap,
        milestones=milestones,
        availability=avail,
        learner_profile=profile,
        harness_inputs=harness_inputs_v1,
        reference_date=roadmap.start_date,
    )
    assert len(result.validated_proposal_data["tasks"]) == 8
    assert llm.called_sequences == [4], "M1..M3 must hit v2 checkpoint despite Tier 2 recovery"
    assert kb.queried_concepts == [("concept-4",)], (
        "Checkpoint-hit milestones M1..M3 must skip KB prefetch completely"
    )
    assert "Cột mốc 4" in tier2.called_titles[0]
    assert all("4" in title for title in tier2.called_titles), "only M4 may be searched"

    # Run 3 (All 4 checkpointed): 0 KB calls, 0 Tier 2 calls, 0 LLM calls!
    kb.queried_concepts.clear()
    tier2.called_titles.clear()
    llm.called_sequences.clear()
    result_all_cached = await decomposer.decompose_and_validate(
        goal=goal,
        roadmap=roadmap,
        milestones=milestones,
        availability=avail,
        learner_profile=profile,
        harness_inputs=harness_inputs_v1,
        reference_date=roadmap.start_date,
    )
    assert len(result_all_cached.validated_proposal_data["tasks"]) == 8
    assert kb.queried_concepts == []
    assert tier2.called_titles == []
    assert llm.called_sequences == []

    # Run 4 (Modify/Delete KnowledgeSource): MUST invalidate v2 checkpoint key and miss cache!
    key_with_src = compute_milestone_checkpoint_key(
        roadmap_id=roadmap.id,
        milestone=milestones[0],
        all_milestones=milestones,
        target_date=roadmap.target_date,
        start_date=roadmap.start_date,
        learner_profile=profile,
        prior_knowledge_level=goal.prior_knowledge_level,
        clarification_context=goal.clarification_context,
        availability=avail,
        knowledge_sources=(learner_src,),
        prompt_checksum="p1",
        model_name="gemini-3.8-flash-medium",
    )
    key_without_src = compute_milestone_checkpoint_key(
        roadmap_id=roadmap.id,
        milestone=milestones[0],
        all_milestones=milestones,
        target_date=roadmap.target_date,
        start_date=roadmap.start_date,
        learner_profile=profile,
        prior_knowledge_level=goal.prior_knowledge_level,
        clarification_context=goal.clarification_context,
        availability=avail,
        knowledge_sources=(),
        prompt_checksum="p1",
        model_name="gemini-3.8-flash-medium",
    )
    assert key_with_src.startswith("v2:")
    assert key_without_src.startswith("v2:")
    assert key_with_src != key_without_src

    harness_inputs_deleted = SimpleNamespace(
        memory_items=(),
        concept_masteries=(),
        knowledge_chunks=(),
        knowledge_sources=(),
    )
    llm.called_sequences.clear()
    await decomposer.decompose_and_validate(
        goal=goal,
        roadmap=roadmap,
        milestones=milestones,
        availability=avail,
        learner_profile=profile,
        harness_inputs=harness_inputs_deleted,
        reference_date=roadmap.start_date,
    )
    assert sorted(llm.called_sequences) == [1, 2, 3, 4], (
        "Deleting learner KnowledgeSource must invalidate all v2 checkpoints"
    )


# ---------------------------------------------------------------------------
# 7. Stage 4: Large-Milestone Outcome Batching, Mid-Milestone Resume & Multi-Wave Scaling
# ---------------------------------------------------------------------------


def test_plan_milestone_outcome_batches_normal_large_and_very_large() -> None:
    from src.planning.application.services.milestone_scoped_decomposer import (
        calculate_batched_multi_wave_pipeline_budget,
        calculate_effective_subjob_waves,
        compute_milestone_checkpoint_key,
        plan_milestone_outcome_batches,
    )

    now = datetime(2026, 11, 28, 6, 0, tzinfo=UTC)
    roadmap_id = uuid7()

    # 1. Normal milestone (600m) -> 1 batch, unchanged
    m_normal = Milestone(
        id=uuid7(),
        roadmap_id=roadmap_id,
        sequence_order=1,
        title="Normal Milestone",
        learning_outcomes=("Outcome 1", "Outcome 2", "Outcome 3"),
        completion_criteria="Complete all normal milestone exercises.",
        estimated_effort_minutes=600,
        required_concepts=("py-core",),
        status=MilestoneStatus.APPROVED,
        created_at=now,
        updated_at=now,
    )
    for preferred in (20, 25):
        short = plan_milestone_outcome_batches(m_normal, opt_session_minutes=preferred)
        assert sum(batch.effort_minutes for batch in short) == 600
        assert all(batch.max_tasks <= 10 for batch in short)
        assert sum(batch.max_tasks for batch in short) == 20
        assert all(
            30 * batch.max_tasks <= batch.effort_minutes <= 45 * batch.min_tasks for batch in short
        )

    normal_batches = plan_milestone_outcome_batches(
        m_normal,
        opt_session_minutes=60,
        max_tasks_per_subjob=10,
        max_minutes_per_subjob=900,
    )
    assert len(normal_batches) == 1
    assert normal_batches[0].batch_index == 1
    assert normal_batches[0].batch_total == 1
    assert normal_batches[0].effort_minutes == 600
    assert normal_batches[0].outcome_indices == (0, 1, 2)
    assert normal_batches[0].outcome_ids == ("M1-O1", "M1-O2", "M1-O3")
    assert normal_batches[0].outcomes == m_normal.learning_outcomes
    assert normal_batches[0].min_tasks == 5
    assert normal_batches[0].max_tasks == 7

    # Single-batch checkpoint key must remain 100% identical with or without batch_spec
    key_plain = compute_milestone_checkpoint_key(
        roadmap_id=roadmap_id,
        milestone=m_normal,
        prompt_checksum="p1",
        model_name="gemini-3.8-flash-medium",
    )
    key_single_batch = compute_milestone_checkpoint_key(
        roadmap_id=roadmap_id,
        milestone=m_normal,
        prompt_checksum="p1",
        model_name="gemini-3.8-flash-medium",
        batch_spec={
            "batch_index": 1,
            "batch_total": 1,
            "outcome_ids": list(normal_batches[0].outcome_ids),
            "effort_minutes": normal_batches[0].effort_minutes,
        },
    )
    assert key_plain == key_single_batch

    # 2. Large milestone (1800m with 6 outcomes) -> split into batches each <=10 tasks & <=900m
    outcomes_6 = tuple(f"Làm chủ năng lực #{i}" for i in range(1, 7))
    m_large = Milestone(
        id=uuid7(),
        roadmap_id=roadmap_id,
        sequence_order=2,
        title="Large Distributed Systems Milestone",
        learning_outcomes=outcomes_6,
        completion_criteria="Build and benchmark a distributed job pipeline.",
        estimated_effort_minutes=1800,
        required_concepts=("dist-consensus", "dist-sharding"),
        status=MilestoneStatus.APPROVED,
        created_at=now,
        updated_at=now,
    )
    large_batches = plan_milestone_outcome_batches(
        m_large,
        opt_session_minutes=60,
        max_tasks_per_subjob=10,
        max_minutes_per_subjob=900,
    )
    assert len(large_batches) == 2
    assert [b.batch_index for b in large_batches] == [1, 2]
    assert all(b.batch_total == 2 for b in large_batches)
    assert all(b.max_tasks <= 10 for b in large_batches)
    assert all(b.effort_minutes <= 900 for b in large_batches)
    assert all(b.effort_minutes >= 30 for b in large_batches)
    assert sum(b.effort_minutes for b in large_batches) == 1800
    assert large_batches[0].outcome_indices == (0, 1, 2)
    assert large_batches[1].outcome_indices == (3, 4, 5)
    assert large_batches[0].outcome_ids == ("M2-O1", "M2-O2", "M2-O3")
    assert large_batches[1].outcome_ids == ("M2-O4", "M2-O5", "M2-O6")
    assert tuple(o for b in large_batches for o in b.outcomes) == outcomes_6

    # Distinct v2 batch checkpoint keys for batch 1 vs batch 2 vs milestone key
    key_m_large = compute_milestone_checkpoint_key(
        roadmap_id=roadmap_id,
        milestone=m_large,
        prompt_checksum="p1",
        model_name="gemini-3.8-flash-medium",
    )
    key_b1 = compute_milestone_checkpoint_key(
        roadmap_id=roadmap_id,
        milestone=m_large,
        prompt_checksum="p1",
        model_name="gemini-3.8-flash-medium",
        batch_spec={
            "batch_index": 1,
            "batch_total": 2,
            "outcome_ids": list(large_batches[0].outcome_ids),
            "effort_minutes": large_batches[0].effort_minutes,
        },
    )
    key_b2 = compute_milestone_checkpoint_key(
        roadmap_id=roadmap_id,
        milestone=m_large,
        prompt_checksum="p1",
        model_name="gemini-3.8-flash-medium",
        batch_spec={
            "batch_index": 2,
            "batch_total": 2,
            "outcome_ids": list(large_batches[1].outcome_ids),
            "effort_minutes": large_batches[1].effort_minutes,
        },
    )
    assert len({key_m_large, key_b1, key_b2}) == 3
    assert key_b1.startswith("v2:") and key_b2.startswith("v2:")

    # 3. Very large milestone (3600m with only 2 outcomes < batch_count) -> >=4 batches each <=10 tasks & <=900m
    outcomes_2 = ("Thiết kế kiến trúc cốt lõi", "Triển khai & tối ưu hóa production")
    m_huge = Milestone(
        id=uuid7(),
        roadmap_id=roadmap_id,
        sequence_order=3,
        title="Very Large Capstone Milestone",
        learning_outcomes=outcomes_2,
        completion_criteria="Ship production capstone with full observability.",
        estimated_effort_minutes=3600,
        required_concepts=("arch-capstone",),
        status=MilestoneStatus.APPROVED,
        created_at=now,
        updated_at=now,
    )
    huge_batches = plan_milestone_outcome_batches(
        m_huge,
        opt_session_minutes=60,
        max_tasks_per_subjob=10,
        max_minutes_per_subjob=900,
    )
    assert len(huge_batches) >= 4
    assert [b.batch_index for b in huge_batches] == list(range(1, len(huge_batches) + 1))
    assert all(b.batch_total == len(huge_batches) for b in huge_batches)
    assert all(b.max_tasks <= 10 for b in huge_batches)
    assert all(b.effort_minutes <= 900 for b in huge_batches)
    assert all(b.effort_minutes >= 30 for b in huge_batches)
    assert sum(b.effort_minutes for b in huge_batches) == 3600
    assert {o for b in huge_batches for o in b.outcomes} == set(outcomes_2)
    assert {oid for b in huge_batches for oid in b.outcome_ids} == {"M3-O1", "M3-O2"}
    assert all(bool(b.phase_label) for b in huge_batches)

    # 4. Accurate multi-wave budget scaling for critical path sequential batches
    total_b, max_b, eff_waves = calculate_effective_subjob_waves([huge_batches], concurrency=6)
    assert total_b == 4
    assert max_b == 4
    assert eff_waves == 4
    budget_huge = calculate_batched_multi_wave_pipeline_budget(
        [m_huge],
        concurrency=6,
        opt_session_minutes=60,
        base_budget_seconds=60.0,
        extra_seconds_per_wave=42.0,
        max_budget_seconds=300.0,
    )
    assert budget_huge == pytest.approx(60.0 + 3 * 42.0)

    budget_large_single = calculate_batched_multi_wave_pipeline_budget(
        [m_large],
        concurrency=6,
        opt_session_minutes=60,
        base_budget_seconds=60.0,
        extra_seconds_per_wave=42.0,
        max_budget_seconds=300.0,
    )
    assert budget_large_single == pytest.approx(102.0)

    budget_capped = calculate_batched_multi_wave_pipeline_budget(
        [m_huge] * 10,
        concurrency=4,
        opt_session_minutes=60,
        base_budget_seconds=60.0,
        extra_seconds_per_wave=42.0,
        max_budget_seconds=300.0,
    )
    assert budget_capped == pytest.approx(300.0)


@pytest.mark.asyncio
async def test_multi_batch_1800m_milestone_e2e_prerequisites_and_mid_milestone_checkpoint_resume() -> (
    None
):
    import json

    now = datetime(2026, 11, 28, 6, 0, tzinfo=UTC)
    user_id = uuid7()
    goal_id = uuid7()
    roadmap_id = uuid7()

    goal = Goal(
        id=goal_id,
        user_id=user_id,
        title="Làm chủ Kiến trúc Hệ thống Phân tán với Python",
        raw_description="Xây dựng hệ thống phân tán chịu lỗi cao, kiểm thử và tối ưu hiệu năng.",
        prior_knowledge_level="INTERMEDIATE",
        target_date=date(2027, 2, 15),
        clarification_context="Học sâu qua dự án thực chiến 30 giờ.",
        created_at=now,
        updated_at=now,
    )
    roadmap = Roadmap(
        id=roadmap_id,
        goal_id=goal_id,
        user_id=user_id,
        title=goal.title,
        description=goal.raw_description,
        start_date=date(2026, 12, 1),
        target_date=date(2027, 2, 15),
        status=RoadmapStatus.INITIALIZED,
        created_at=now,
        updated_at=now,
    )
    large_milestone = Milestone(
        id=uuid7(),
        roadmap_id=roadmap_id,
        sequence_order=1,
        title="Thiết kế & Triển khai Distributed Event Pipeline",
        description="Phân rã cột mốc lớn 1800 phút với 6 kết quả học tập.",
        learning_outcomes=(
            "Thiết kế giao thức truyền thông bất đồng bộ",
            "Cài đặt cơ chế retry và idempotency an toàn",
            "Xây dựng hàng đợi sự kiện phân vùng",
            "Tối ưu hóa lưu trữ và lập chỉ mục dữ liệu lớn",
            "Triển khai giám sát độ trễ và cảnh báo lỗi",
            "Hoàn thiện dự án tổng hợp kiểm thử tải thực tế",
        ),
        completion_criteria="Triển khai hoàn chỉnh pipeline chịu lỗi và vượt qua bài kiểm thử tải.",
        estimated_effort_minutes=1800,
        required_concepts=("dist-async", "dist-observability"),
        status=MilestoneStatus.APPROVED,
        created_at=now,
        updated_at=now,
    )
    avail = AvailabilityConfigurationDTO(
        mode="MODE_A",
        default_daily_quota_minutes=180,
        daily_quota_minutes={},
        disabled_weekdays=frozenset(),
        availability_slots=(),
        timezone="UTC",
    )
    resource = LearningResource(
        resource_id=compute_deterministic_resource_id(
            url="https://docs.python.org/3/library/asyncio.html",
            title="Python Asyncio Official Docs",
        ),
        title="Python Asyncio Official Docs",
        url="https://docs.python.org/3/library/asyncio.html",
        type="DOCS",
        description="Complete official asyncio reference with streams, queues, and tasks.",
    )

    class _BatchAwareMockLLM:
        model_identifier = "gemini-3.8-flash-medium"
        last_model_used = "gemini-3.8-flash-medium"
        last_degraded_model_used = False

        def __init__(self, *, fail_batch_2: bool = False) -> None:
            self.fail_batch_2 = fail_batch_2
            self.called_batches: list[int] = []
            self.prompts_by_batch: dict[int, str] = {}

        def resolve_model_for_thinking_level(self, thinking_level: str) -> str:
            return f"gemini-3.8-flash-{thinking_level.lower()}"

        async def generate_structured(
            self,
            *,
            system_prompt: str,
            user_prompt: str,
            response_schema: dict[str, Any],
            model_name: str | None = None,
            timeout_seconds: float | None = None,
            tools: Sequence[LLMToolDeclarationDTO] | None = None,
            tool_executor: LLMToolExecutor | None = None,
            max_tool_calls: int = 0,
            thinking_level: str | None = None,
        ) -> LLMGenerationResult:
            del system_prompt, response_schema, model_name, timeout_seconds, tools, tool_executor
            del max_tool_calls, thinking_level
            assert "[MILESTONE_OUTCOME_BATCH_SCOPE]" in user_prompt
            scope_tail = user_prompt.split("[MILESTONE_OUTCOME_BATCH_SCOPE]", 1)[1].strip()
            scope_json_line = scope_tail.splitlines()[1].strip()
            scope = json.loads(scope_json_line)
            batch_idx = int(scope["batch_index"])
            self.called_batches.append(batch_idx)
            self.prompts_by_batch[batch_idx] = user_prompt

            if batch_idx == 1:
                assert "[PREVIOUS_BATCH_TASKS]" not in user_prompt
                return LLMGenerationResult(
                    payload={
                        "tasks": [
                            {
                                "task_id": "T1",
                                "milestone_id": str(large_milestone.id),
                                "title": "Phân tích giao thức truyền thông bất đồng bộ",
                                "description": "Nghiên cứu mô hình event loop và backpressure.",
                                "learning_objective": "Thiết kế kiến trúc truyền thông bất đồng bộ ổn định.",
                                "completion_criteria": "Viết hoàn chỉnh tài liệu thiết kế giao thức kèm 3 sơ đồ tuần tự.",
                                "task_type": "THEORY",
                                "estimated_minutes": 120,
                                "covered_outcome_ids": ["M1-O1"],
                                "concept_ids": ["dist-async"],
                                "resource_ids": [resource.resource_id],
                            },
                            {
                                "task_id": "T2",
                                "milestone_id": str(large_milestone.id),
                                "title": "Thực hành cơ chế retry và idempotency key",
                                "description": "Lập trình middleware retry theo exponential backoff.",
                                "learning_objective": "Cài đặt thành công bộ xử lý lũy đẳng không trùng lặp.",
                                "completion_criteria": "Chạy vượt qua 10 unit test kiểm chứng idempotency khi retry 3 lần.",
                                "task_type": "PRACTICE",
                                "estimated_minutes": 120,
                                "covered_outcome_ids": ["M1-O2"],
                                "concept_ids": ["dist-async"],
                                "resource_ids": [resource.resource_id],
                            },
                            {
                                "task_id": "T3",
                                "milestone_id": str(large_milestone.id),
                                "title": "Xây dựng hàng đợi sự kiện phân vùng chịu lỗi",
                                "description": "Triển khai consumer group với phân vùng khóa ổn định.",
                                "learning_objective": "Xây dựng hàng đợi phân vùng đảm bảo thứ tự sự kiện.",
                                "completion_criteria": "Hoàn thành mô-đun queue xử lý >= 500 sự kiện/giây qua test tích hợp.",
                                "task_type": "PRACTICE",
                                "estimated_minutes": 120,
                                "covered_outcome_ids": ["M1-O3"],
                                "concept_ids": ["dist-async"],
                                "resource_ids": [resource.resource_id],
                            },
                        ],
                        "dependencies": [
                            {"predecessor_id": "T1", "successor_id": "T2", "is_mandatory": True},
                            {"predecessor_id": "T2", "successor_id": "T3", "is_mandatory": True},
                        ],
                    },
                    prompt_tokens=150,
                    output_tokens=200,
                    thinking_tokens=30,
                    model_id="gemini-3.8-flash-medium",
                )

            assert batch_idx == 2
            # Batches run in parallel: scope of the siblings is known, their tasks are not.
            assert "[SIBLING_BATCH_SCOPES]" in user_prompt
            assert "[PREVIOUS_BATCH_TASKS]" not in user_prompt

            if self.fail_batch_2:
                raise TimeoutError("Simulated timeout during Batch 2 of large milestone")

            return LLMGenerationResult(
                payload={
                    "tasks": [
                        {
                            "task_id": "T1",
                            "milestone_id": str(large_milestone.id),
                            "title": "Tối ưu lập chỉ mục và truy vấn dữ liệu phân vùng",
                            "description": "Phân tích EXPLAIN ANALYZE cho bảng sự kiện lớn.",
                            "learning_objective": "Tối ưu truy vấn lưu trữ với chỉ mục tổng hợp phù hợp.",
                            "completion_criteria": "Giảm thời gian truy vấn mẫu xuống < 20ms và lập bảng so sánh 5 truy vấn.",
                            "task_type": "PRACTICE",
                            "estimated_minutes": 120,
                            "covered_outcome_ids": ["M1-O4"],
                            "concept_ids": ["dist-observability"],
                            "resource_ids": [resource.resource_id],
                        },
                        {
                            "task_id": "T2",
                            "milestone_id": str(large_milestone.id),
                            "title": "Thiết lập giám sát độ trễ và cảnh báo lỗi tự động",
                            "description": "Thu thập metric p95/p99 và cấu hình ngưỡng cảnh báo.",
                            "learning_objective": "Triển khai bảng theo dõi độ trễ và tỉ lệ lỗi thời gian thực.",
                            "completion_criteria": "Xây dựng hoàn chỉnh dashboard giám sát 4 chỉ số và viết 3 quy tắc cảnh báo.",
                            "task_type": "PRACTICE",
                            "estimated_minutes": 120,
                            "covered_outcome_ids": ["M1-O5"],
                            "concept_ids": ["dist-observability"],
                            "resource_ids": [resource.resource_id],
                        },
                        {
                            "task_id": "T3",
                            "milestone_id": str(large_milestone.id),
                            "title": "Dự án tổng hợp kiểm thử tải và nghiệm thu pipeline",
                            "description": "Chạy kịch bản stress test toàn tuyến và tổng kết báo cáo.",
                            "learning_objective": "Đánh giá sức chịu tải và độ tin cậy của toàn bộ pipeline.",
                            "completion_criteria": "Hoàn thành dự án tổng hợp, chạy 3 kịch bản tải và viết báo cáo nghiệm thu >= 500 từ.",
                            "task_type": "PROJECT",
                            "estimated_minutes": 120,
                            "covered_outcome_ids": ["M1-O6"],
                            "concept_ids": ["dist-observability"],
                            "resource_ids": [resource.resource_id],
                        },
                    ],
                    "dependencies": [
                        {"predecessor_id": "T1", "successor_id": "T2", "is_mandatory": True},
                        {"predecessor_id": "T2", "successor_id": "T3", "is_mandatory": True},
                    ],
                },
                prompt_tokens=170,
                output_tokens=210,
                thinking_tokens=35,
                model_id="gemini-3.8-flash-medium",
            )

        async def stream_structured(self, **kwargs: Any) -> AsyncIterator[str]:
            del kwargs
            yield "{}"

    checkpoint_store = InMemoryMilestoneCheckpointStore(durable=True)
    kb = _FakeKnowledgeBasePort([resource])
    profile = LearnerProfileDTO(
        user_id=user_id,
        opt_session_minutes=60,
        estimation_bias_beta=1.0,
        peak_productivity_slots={},
    )

    # Run 1: Batch 1 succeeds and saves batch checkpoint; Batch 2 times out!
    llm_run1 = _BatchAwareMockLLM(fail_batch_2=True)
    decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=llm_run1,  # type: ignore[arg-type]
        knowledge_base=kb,  # type: ignore[arg-type]
        enable_tier3_judge=False,
        user_id=user_id,
        goal_id=goal_id,
        roadmap_id=roadmap_id,
        max_concurrency=4,
        checkpoint_store=checkpoint_store,
    )
    with pytest.raises(MilestoneDecompositionTimeoutError) as exc_info:
        await decomposer.decompose_and_validate(
            goal=goal,
            roadmap=roadmap,
            milestones=[large_milestone],
            availability=avail,
            learner_profile=profile,
            reference_date=roadmap.start_date,
        )
    assert llm_run1.called_batches == [1, 2, 2]  # Retry only the timed-out batch within its budget.
    assert exc_info.value.resumable is True
    assert len(checkpoint_store) == 1  # Batch 1 checkpoint saved!

    # Run 2 (Resume): Batch 1 hits batch checkpoint (0 LLM calls!), ONLY Batch 2 executes!
    llm_run2 = _BatchAwareMockLLM(fail_batch_2=False)
    decomposer_resume = MilestoneScopedTaskDecomposer(
        llm_provider=llm_run2,  # type: ignore[arg-type]
        knowledge_base=kb,  # type: ignore[arg-type]
        enable_tier3_judge=False,
        user_id=user_id,
        goal_id=goal_id,
        roadmap_id=roadmap_id,
        max_concurrency=4,
        checkpoint_store=checkpoint_store,
    )
    gate_result = await decomposer_resume.decompose_and_validate(
        goal=goal,
        roadmap=roadmap,
        milestones=[large_milestone],
        availability=avail,
        learner_profile=profile,
        reference_date=roadmap.start_date,
    )
    assert llm_run2.called_batches == [2], (
        "Resume must skip Batch 1 via batch checkpoint and only call LLM for Batch 2"
    )

    merged_tasks = gate_result.validated_proposal_data["tasks"]
    merged_deps = gate_result.validated_proposal_data["dependencies"]
    assert [t["task_id"] for t in merged_tasks] == ["T1", "T2", "T3", "T4", "T5", "T6"]
    covered_outcomes = {oid for task in merged_tasks for oid in task.get("covered_outcome_ids", [])}
    assert covered_outcomes == {"M1-O1", "M1-O2", "M1-O3", "M1-O4", "M1-O5", "M1-O6"}
    dep_edges = {(d["predecessor_id"], d["successor_id"]) for d in merged_deps}
    assert ("T3", "T4") in dep_edges, "Batch 1 sink must be linked to Batch 2 source"
    assert {("T1", "T2"), ("T2", "T3"), ("T3", "T4"), ("T4", "T5"), ("T5", "T6")} <= dep_edges

    # Run 3 (Full Resume): Entire milestone hits full-milestone checkpoint with 0 LLM calls!
    llm_run3 = _BatchAwareMockLLM(fail_batch_2=False)
    decomposer_cached = MilestoneScopedTaskDecomposer(
        llm_provider=llm_run3,  # type: ignore[arg-type]
        knowledge_base=kb,  # type: ignore[arg-type]
        enable_tier3_judge=False,
        user_id=user_id,
        goal_id=goal_id,
        roadmap_id=roadmap_id,
        max_concurrency=4,
        checkpoint_store=checkpoint_store,
    )
    gate_result_cached = await decomposer_cached.decompose_and_validate(
        goal=goal,
        roadmap=roadmap,
        milestones=[large_milestone],
        availability=avail,
        learner_profile=profile,
        reference_date=roadmap.start_date,
    )
    assert llm_run3.called_batches == []
    assert len(gate_result_cached.validated_proposal_data["tasks"]) == 6
