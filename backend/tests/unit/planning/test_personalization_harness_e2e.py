"""End-to-end unit verification for the FocusFlow Personalization Pipeline."""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

import pytest
from uuid6 import uuid7

from src.account.infrastructure.adapters.learner_profile_query_adapter import (
    LearnerProfileQueryAdapter,
)
from src.account.infrastructure.orm.learner_memory_orm import (
    LearnerConceptMasteryORM,
    LearnerMemoryItemORM,
)
from src.account.public_api import (
    ConceptMasterySnapshotDTO,
    LearnerMemoryItemSnapshotDTO,
    LearnerProfileDTO,
    QuotaFacadePort,
)
from src.evaluation.application.dtos.intelligence import (
    GenerateWeeklyReviewRequestDTO,
    SubmitProofRequestDTO,
)
from src.evaluation.application.use_cases.intelligence import (
    GenerateWeeklyReviewUseCase,
    SubmitMilestoneProofUseCase,
)
from src.evaluation.domain.models.intelligence import MilestoneProof, WeeklyReview
from src.execution.public_api import ExistingScheduledTaskDTO, WeeklyExecutionMetricsDTO
from src.planning.application.dtos.planning_dtos import (
    ClarificationAnswerItem,
    ClarificationOption,
    ClarificationQuestion,
)
from src.planning.application.services.roadmap_context_builder import RoadmapContextBuilder
from src.planning.application.use_cases.clarification_use_cases import (
    GenerateClarificationQuestionsUseCase,
    SubmitClarificationAnswersUseCase,
)
from src.planning.domain.models.goal import Goal
from src.planning.domain.services.spatio_temporal_engine import SpatioTemporalRuleEngine
from src.planning.domain.services.validation_types import (
    AvailabilityConfigurationDTO,
    AvailabilitySlotDTO,
)
from src.planning.public_api import MilestoneOwnershipDTO
from src.shared_kernel.application.harness.models import (
    WorkflowRun,
    WorkflowStatus,
    WorkflowStepExecution,
    WorkflowType,
)
from src.shared_kernel.application.llm_port import LLMGenerationResult, LLMProviderPort
from tests.helpers.llm_stubs import StubLLMAdapter


class _ScalarResult:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def scalars(self) -> _ScalarResult:
        return self

    def all(self) -> list[Any]:
        return list(self._rows)

    def scalar_one_or_none(self) -> Any | None:
        return self._rows[0] if self._rows else None


class _InMemoryAsyncSession:
    """Lightweight SQLAlchemy AsyncSession test double for LearnerProfileQueryAdapter."""

    def __init__(self) -> None:
        self.memories: list[LearnerMemoryItemORM] = []
        self.masteries: list[LearnerConceptMasteryORM] = []
        self.flushed = False

    def add(self, obj: Any) -> None:
        if isinstance(obj, LearnerMemoryItemORM):
            self.memories.append(obj)
        elif isinstance(obj, LearnerConceptMasteryORM):
            self.masteries.append(obj)

    async def flush(self) -> None:
        self.flushed = True

    async def execute(self, stmt: Any) -> _ScalarResult:
        from typing import cast

        from sqlalchemy.dialects import postgresql

        pg_dialect = cast(Any, postgresql).dialect()
        compiled = str(
            stmt.compile(
                dialect=pg_dialect,
                compile_kwargs={"literal_binds": True},
            )
        )
        if "FROM learner_memory_items" in compiled:
            rows = list(self.memories)
            if "status != 'REJECTED'" in compiled:
                rows = [r for r in rows if r.status != "REJECTED"]
            eq_mem = re.search(r"memory_key\s*=\s*'([^']*)'", compiled)
            if eq_mem is not None:
                target_mk = eq_mem.group(1)
                rows = [r for r in rows if r.memory_key == target_mk]
            elif "memory_key IN (" in compiled:
                rows = [r for r in rows if f"'{r.memory_key}'" in compiled]
            rows.sort(
                key=lambda r: (
                    float(r.confidence),
                    r.updated_at or datetime.min.replace(tzinfo=UTC),
                ),
                reverse=True,
            )
            return _ScalarResult(rows)

        if "FROM learner_concept_masteries" in compiled:
            rows_m = list(self.masteries)
            eq_ck = re.search(r"concept_key\s*=\s*'([^']*)'", compiled)
            if eq_ck is not None:
                target_ck = eq_ck.group(1)
                rows_m = [x for x in rows_m if x.concept_key == target_ck]
            rows_m.sort(
                key=lambda m: m.updated_at or datetime.min.replace(tzinfo=UTC),
                reverse=True,
            )
            return _ScalarResult(rows_m)

        return _ScalarResult([])


class _FakeUoW:
    def __init__(self) -> None:
        self.committed = False

    async def __aenter__(self) -> _FakeUoW:
        return self

    async def __aexit__(self, *args: object) -> None:
        del args

    async def commit(self) -> None:
        self.committed = True

    async def rollback(self) -> None:
        self.committed = False

    async def close(self) -> None:
        return None


def test_1_concept_mastery_snapshot_dto_preserved_in_roadmap_context_builder() -> None:
    """Verify real ConceptMasterySnapshotDTO instances serialize with readable names, status, and blind-UUID filtering."""
    user_id = uuid7()
    blind_ms_id = uuid7()
    masteries = [
        ConceptMasterySnapshotDTO(
            user_id=user_id,
            concept_id=f"milestone:{blind_ms_id}",
            mastery_score=0.42,
            status="NEEDS_REINFORCEMENT",
            evidence_count=1,
            concept_name="",
            last_evidence_type="PROVE_MODE",
        ),
        ConceptMasterySnapshotDTO(
            user_id=user_id,
            concept_id="python_asyncio",
            mastery_score=0.42,
            status="NEEDS_REINFORCEMENT",
            evidence_count=1,
            concept_name="python asyncio",
            last_evidence_type="PROVE_MODE",
        ),
        ConceptMasterySnapshotDTO(
            user_id=user_id,
            concept_id="pydantic_v2",
            mastery_score=0.88,
            status="MASTERED",
            evidence_count=2,
            concept_name="pydantic v2",
            last_evidence_type="PROVE_MODE",
        ),
    ]
    memories = [
        LearnerMemoryItemSnapshotDTO(
            id=uuid7(),
            user_id=user_id,
            category="PREFERENCE",
            memory_key="preference:learning_style",
            memory_value="70% thực hành làm dự án nhỏ, 30% lý thuyết cốt lõi",
            confidence=1.0,
            source_workflow="GOAL_CLARIFICATION",
            status="CONFIRMED",
        )
    ]

    assembled = RoadmapContextBuilder.assemble_harness_context(
        workflow_stage="TASK_DECOMPOSITION",
        base_context_text="[USER_PROVIDED_FACTS]\ngoal: FastAPI Backend",
        memory_items=memories,
        concept_masteries=masteries,
    )

    layer = RoadmapContextBuilder.format_learner_memory_layer(memories, masteries)
    serialized_masteries = layer["concept_masteries"]
    assert len(serialized_masteries) == 2
    keys = [m["concept_key"] for m in serialized_masteries]
    assert "python asyncio" in keys
    assert "pydantic v2" in keys
    assert all(str(blind_ms_id) not in m["concept_key"] for m in serialized_masteries)

    statuses_by_key = {m["concept_key"]: m["status"] for m in serialized_masteries}
    assert statuses_by_key["python asyncio"] == "NEEDS_REINFORCEMENT"
    assert statuses_by_key["pydantic v2"] == "MASTERED"
    assert "python asyncio" in assembled.text
    assert "NEEDS_REINFORCEMENT" in assembled.text
    assert str(blind_ms_id) not in assembled.text

    # Single milestone:<uuid> with decoded concept_name outputs the decoded milestone title
    single_decoded = [
        ConceptMasterySnapshotDTO(
            user_id=user_id,
            concept_id=f"milestone:{blind_ms_id}",
            mastery_score=0.55,
            status="DEVELOPING",
            evidence_count=1,
            concept_name="MVCC and Isolation Levels",
            last_evidence_type="PROVE_MODE",
        )
    ]
    single_layer = RoadmapContextBuilder.format_learner_memory_layer((), single_decoded)
    assert len(single_layer["concept_masteries"]) == 1
    assert single_layer["concept_masteries"][0]["concept_key"] == "MVCC and Isolation Levels"
    assert single_layer["concept_masteries"][0]["status"] == "DEVELOPING"


@pytest.mark.asyncio
async def test_2_weekly_review_and_adapter_preserve_bottleneck_and_action_recommendations() -> None:
    """Verify GenerateWeeklyReviewUseCase + LearnerProfileQueryAdapter preserve bottleneck and action_recommendations."""
    user_id = uuid7()
    roadmap_id = uuid7()
    fake_session = _InMemoryAsyncSession()
    adapter = LearnerProfileQueryAdapter(fake_session)  # type: ignore[arg-type]

    # Also verify cold-start opt_session_minutes == 25
    cold_profile = await adapter.get_learner_profile(user_id)
    assert isinstance(cold_profile, LearnerProfileDTO)
    assert cold_profile.opt_session_minutes == 25

    class _EvalRepo:
        async def create_weekly_review(
            self,
            *,
            roadmap_id: UUID,
            user_id: UUID,
            period_start: date,
            period_end: date,
            reflection: dict[str, Any],
        ) -> WeeklyReview:
            return WeeklyReview(
                roadmap_id=roadmap_id,
                user_id=user_id,
                period_start=period_start,
                period_end=period_end,
                quantitative_summary={},
                strengths_feedback="",
                bottlenecks_feedback="",
                action_recommendations="",
                user_reflection_payload=reflection,
            )

        async def save_weekly_review(
            self, review: WeeklyReview, *, model_used: str = "mock"
        ) -> None:
            del review, model_used

        async def get_user_proof_metrics(self, uid: UUID) -> dict[str, Any]:
            del uid
            return {"proofs_count": 1, "avg_proof_score": 60.0, "avg_proof_confidence": 0.75}

    class _Ownership:
        async def get_milestone(self, mid: UUID) -> MilestoneOwnershipDTO | None:
            del mid
            return None

        async def roadmap_belongs_to(self, rid: UUID, uid: UUID) -> bool:
            return rid == roadmap_id and uid == user_id

    class _ExecMetrics:
        async def get_roadmap_period_metrics(self, **kwargs: Any) -> WeeklyExecutionMetricsDTO:
            del kwargs
            return WeeklyExecutionMetricsDTO(
                completed_minutes=120,
                planned_minutes=240,
                completed_sessions_count=3,
                completed_tasks_count=2,
                planned_tasks_count=4,
                overdue_tasks_count=2,
                adherence_rate_pct=50.0,
            )

    class _ReviewLLM:
        async def generate_structured(self, **kwargs: Any) -> LLMGenerationResult:
            del kwargs
            return LLMGenerationResult(
                payload={
                    "strengths_feedback": "Hoàn thành 120 phút trên 240 phút kế hoạch.",
                    "bottlenecks_feedback": "Còn 2 nhiệm vụ thực hành quá hạn vào giữa tuần.",
                    "action_recommendations": (
                        "Ưu tiên hoàn thành 2 nhiệm vụ quá hạn trước thứ Tư; "
                        "Ôn lại phần async lock trước khi làm project."
                    ),
                },
                prompt_tokens=40,
                output_tokens=30,
                model_id="gemini-3.8-flash",
            )

        async def stream_structured(self, **kwargs: Any) -> AsyncIterator[str]:
            del kwargs
            yield "{}"

    uc = GenerateWeeklyReviewUseCase(
        repository=_EvalRepo(),  # type: ignore[arg-type]
        ownership=_Ownership(),
        uow=_FakeUoW(),  # type: ignore[arg-type]
        learner_memory_port=adapter,
        execution_metrics_port=_ExecMetrics(),
        llm_provider=_ReviewLLM(),  # type: ignore[arg-type]
    )
    await uc.execute(
        user_id,
        GenerateWeeklyReviewRequestDTO(
            roadmap_id=roadmap_id,
            period_start=date(2026, 11, 2),
            period_end=date(2026, 11, 8),
            reflection={"note": "Bị kẹt phần async lock"},
        ),
    )

    items = await adapter.list_active_memory_items(user_id)
    assert len(items) == 1
    mem_val = items[0].memory_value
    assert "Hoàn thành 120 phút" in mem_val
    assert "Điểm nghẽn: Còn 2 nhiệm vụ thực hành quá hạn vào giữa tuần." in mem_val
    assert "Khuyến nghị:" in mem_val
    assert "Ưu tiên hoàn thành 2 nhiệm vụ quá hạn trước thứ Tư" in mem_val
    assert "Ôn lại phần async lock trước khi làm project." in mem_val


@pytest.mark.asyncio
async def test_3_submit_milestone_proof_records_milestone_and_required_concepts_with_title() -> (
    None
):
    """SubmitMilestoneProofUseCase writes milestone:<uuid> + per-concept masteries for TESTED concepts
    only (v3): a concept no question examined must not inherit a score."""
    user_id = uuid7()
    roadmap_id = uuid7()
    milestone_id = uuid7()
    fake_session = _InMemoryAsyncSession()
    adapter = LearnerProfileQueryAdapter(fake_session)  # type: ignore[arg-type]

    proof = MilestoneProof(
        milestone_id=milestone_id,
        user_id=user_id,
        status="READY",
        questions=[{"id": "q1", "prompt": "Giải thích MVCC và Snapshot Isolation."}],
        question_meta=[
            {
                "id": "q1",
                "role": "CONCEPTUAL",
                "prompt": "Giải thích MVCC và Snapshot Isolation.",
                "concept_keys": ["mvcc_core", "snapshot_isolation"],
                "assessment_focus": "xmin/xmax, snapshot nhìn thấy phiên bản đã commit",
            }
        ],
    )

    class _ProofRepo:
        async def get_owned_proof(self, pid: UUID, uid: UUID) -> MilestoneProof | None:
            return proof if pid == proof.id and uid == user_id else None

        async def save_proof(self, p: MilestoneProof) -> None:
            del p

    class _Ownership:
        async def get_milestone(self, mid: UUID) -> MilestoneOwnershipDTO | None:
            if mid != milestone_id:
                return None
            return MilestoneOwnershipDTO(
                milestone_id=milestone_id,
                roadmap_id=roadmap_id,
                user_id=user_id,
                title="MVCC & Isolation Levels",
                required_concepts=("mvcc_core", "snapshot_isolation"),
                unverified_concepts=("write_skew_prevention",),
            )

        async def roadmap_belongs_to(self, rid: UUID, uid: UUID) -> bool:
            return rid == roadmap_id and uid == user_id

    class _GraderLLM:
        async def generate_structured(self, **kwargs: Any) -> LLMGenerationResult:
            del kwargs
            return LLMGenerationResult(
                payload={
                    "question_grades": [
                        {
                            "question_id": "q1",
                            "points": 18,
                            "is_addressed": True,
                            "mistake_category": "LACK_OF_PRACTICE",
                            "evidence": "Còn thiếu ví dụ write skew.",
                        }
                    ],
                    "corrective_action": "Thực hành thêm tình huống write skew trên PostgreSQL.",
                },
                prompt_tokens=30,
                output_tokens=25,
                model_id="gemini-3.8-flash",
            )

        async def stream_structured(self, **kwargs: Any) -> AsyncIterator[str]:
            del kwargs
            yield "{}"

    uc = SubmitMilestoneProofUseCase(
        repository=_ProofRepo(),  # type: ignore[arg-type]
        uow=_FakeUoW(),  # type: ignore[arg-type]
        ownership=_Ownership(),
        learner_memory_port=adapter,
        llm_provider=_GraderLLM(),  # type: ignore[arg-type]
    )
    res = await uc.execute(
        user_id=user_id,
        milestone_id=milestone_id,
        proof_id=proof.id,
        request=SubmitProofRequestDTO(
            answers=[{"question_id": "q1", "answer": "MVCC dùng xmin/xmax."}],
            confidence=0.8,
        ),
    )
    assert res.status == "NEEDS_REVIEW"
    assert res.score == 45  # single-question proof: 18/40 points

    snapshots = await adapter.list_concept_masteries(user_id)
    by_id = {s.concept_id: s for s in snapshots}
    assert f"milestone:{milestone_id}" in by_id
    assert by_id[f"milestone:{milestone_id}"].concept_name == "MVCC & Isolation Levels"
    assert by_id[f"milestone:{milestone_id}"].last_evidence_type == "PROVE_MODE"
    assert "mvcc_core" in by_id
    assert by_id["mvcc_core"].concept_name == "mvcc core"
    assert by_id["mvcc_core"].status == "NEEDS_REINFORCEMENT"
    assert "snapshot_isolation" in by_id
    assert by_id["mvcc_core"].mastery_score == pytest.approx(0.45)
    assert by_id["mvcc_core"].mistake_pattern_summary == {"LACK_OF_PRACTICE": 1}
    assert by_id["mvcc_core"].next_review_at is not None
    # Never examined by any question -> no evidence, no fabricated mastery.
    assert "write_skew_prevention" not in by_id

    mem_items = await adapter.list_active_memory_items(user_id)
    assert len(mem_items) == 1
    assert "MVCC & Isolation Levels" in mem_items[0].memory_value
    assert (
        "Cần củng cố: Thực hành thêm tình huống write skew trên PostgreSQL."
        in mem_items[0].memory_value
    )


@pytest.mark.asyncio
async def test_4_clarification_deterministic_explicit_extraction_zero_llm_calls_and_observed_dimensions() -> (
    None
):
    """Verify Clarification extracts EXPLICIT CONFIRMED memories with 0 LLM calls and skips known dimensions on next Goal."""
    user_id = uuid7()
    goal_1 = Goal(id=uuid7(), user_id=user_id, title="Học FastAPI", raw_description="")
    goal_2 = Goal(
        id=uuid7(),
        user_id=user_id,
        title="Xây dựng dự án Microservices thực chiến hoàn chỉnh",
        raw_description="Xây dựng dự án Microservices hoàn chỉnh với Docker và RabbitMQ.",
        target_date=date(2026, 12, 31),
        clarification_context='{"input_provenance": {"target_date": "USER_EXPLICIT"}}',
    )

    class _GoalRepo:
        def __init__(self) -> None:
            self.goals: dict[UUID, Goal] = {goal_1.id: goal_1, goal_2.id: goal_2}

        async def get_by_id_for_user(self, goal_id: UUID, user_id: UUID) -> Goal | None:
            g = self.goals.get(goal_id)
            return g if g is not None and g.user_id == user_id else None

        async def save(self, g: Goal) -> Goal:
            self.goals[g.id] = g
            return g

    class _WorkflowRepo:
        def __init__(self) -> None:
            self.runs: dict[UUID, WorkflowRun] = {}
            self.steps: list[WorkflowStepExecution] = []

        async def add_run(self, run: WorkflowRun) -> None:
            self.runs[run.id] = run

        async def get_run(self, run_id: UUID, *, user_id: UUID | None = None) -> WorkflowRun | None:
            r = self.runs.get(run_id)
            return r if r is not None and (user_id is None or r.user_id == user_id) else None

        async def get_active_run_for_goal(
            self, gid: UUID, uid: UUID, wf_type: WorkflowType
        ) -> WorkflowRun | None:
            del wf_type
            return next(
                (
                    r
                    for r in self.runs.values()
                    if r.goal_id == gid
                    and r.user_id == uid
                    and r.status in {WorkflowStatus.RUNNING, WorkflowStatus.PAUSED_WAITING_USER}
                ),
                None,
            )

        async def save_run(self, run: WorkflowRun) -> None:
            self.runs[run.id] = run

        async def add_step(self, step: WorkflowStepExecution) -> None:
            self.steps.append(step)

    class _ZeroCallSpyLLM(LLMProviderPort):
        def __init__(self) -> None:
            self.calls = 0

        async def generate_structured(self, **kwargs: Any) -> LLMGenerationResult:
            del kwargs
            self.calls += 1
            raise AssertionError("LLM must NOT be invoked during clarification answer extraction!")

        async def stream_structured(self, **kwargs: Any) -> AsyncIterator[str]:
            del kwargs
            self.calls += 1
            yield "{}"

    class _DummyQuota(QuotaFacadePort):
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
            del user_id, operation_type, cost, ttl_seconds
            return uuid7()

        async def commit_reservation(
            self,
            reservation_id: UUID,
            prompt_tokens: int = 0,
            completion_tokens: int = 0,
            model_name: str = "gemini-3.8-flash",
        ) -> None:
            del reservation_id, prompt_tokens, completion_tokens, model_name

        async def release_reservation(self, reservation_id: UUID, reason: str = "RELEASED") -> None:
            del reservation_id, reason

        async def expire_stale_reservations(self, now: datetime | None = None) -> int:
            del now
            return 0

        async def record_attempt_usage(self, **kwargs: Any) -> Any:
            del kwargs
            return None

    fake_session = _InMemoryAsyncSession()
    memory_adapter = LearnerProfileQueryAdapter(fake_session)  # type: ignore[arg-type]
    goal_repo = _GoalRepo()
    wf_repo = _WorkflowRepo()
    spy_llm = _ZeroCallSpyLLM()
    now = datetime(2026, 11, 2, 10, 0, tzinfo=UTC)

    session_id = uuid7()
    session_questions = [
        ClarificationQuestion(
            id="q1",
            question_id="q1",
            question="Phong cách học tập bạn ưu tiên?",
            question_type="single_choice",
            options=[
                ClarificationOption(
                    id="q1-o1", label="70% thực hành làm dự án nhỏ, 30% lý thuyết cốt lõi"
                ),
                ClarificationOption(id="q1-o2", label="50% lý thuyết - 50% thực hành"),
            ],
            diagnostic_dimension="LEARNING_PREFERENCE",
        ),
        ClarificationQuestion(
            id="q2",
            question_id="q2",
            question="Mức độ chuyên sâu mong muốn?",
            question_type="single_choice",
            options=[
                ClarificationOption(
                    id="q2-o1", label="Mức chuẩn production: Unit test, clean code, Docker hóa"
                ),
                ClarificationOption(id="q2-o2", label="Mức cơ bản"),
            ],
            diagnostic_dimension="DESIRED_DEPTH",
        ),
        ClarificationQuestion(
            id="q3",
            question_id="q3",
            question="Nhịp học hàng tuần của bạn?",
            question_type="single_choice",
            options=[
                ClarificationOption(
                    id="q3-o1", label="Chỉ học được buổi tối các ngày trong tuần (1.5h/ngày)"
                ),
                ClarificationOption(id="q3-o2", label="Dồn vào cuối tuần"),
            ],
            diagnostic_dimension="LEARNING_CONSTRAINTS",
        ),
        ClarificationQuestion(
            id="q4",
            question_id="q4",
            question="Kinh nghiệm nền tảng trước đây?",
            question_type="single_choice",
            options=[
                ClarificationOption(id="q4-o1", label="Đã tự code mini-project Python"),
                ClarificationOption(id="q4-o2", label="Chưa biết gì"),
            ],
            diagnostic_dimension="PRIOR_KNOWLEDGE",
        ),
    ]
    paused_run = WorkflowRun(
        id=session_id,
        user_id=user_id,
        goal_id=goal_1.id,
        roadmap_id=None,
        workflow_type=WorkflowType.PLAN_CREATION,
        current_step="CLARIFICATION_ROUND_1",
        status=WorkflowStatus.RUNNING,
        context_snapshot={
            "round": 1,
            "questions": [q.model_dump(mode="json") for q in session_questions],
            "information_gaps": [],
            "answers": [],
        },
        started_at=now,
    ).pause(now=now, waiting_step="CLARIFICATION_ROUND_1")
    await wf_repo.add_run(paused_run)

    submit_uc = SubmitClarificationAnswersUseCase(
        goal_repo=goal_repo,  # type: ignore[arg-type]
        uow=_FakeUoW(),  # type: ignore[arg-type]
        workflow_repo=wf_repo,  # type: ignore[arg-type]
        quota_facade=None,
        llm_provider=spy_llm,
        learner_memory_port=memory_adapter,
    )
    await submit_uc.execute_turn(
        user_id=user_id,
        goal_id=goal_1.id,
        session_id=session_id,
        round_number=1,
        answers=[
            ClarificationAnswerItem(question_id="q1", selected_option_ids=["q1-o1"]),
            ClarificationAnswerItem(question_id="q2", selected_option_ids=["q2-o1"]),
            ClarificationAnswerItem(question_id="q3", selected_option_ids=["q3-o1"]),
            ClarificationAnswerItem(question_id="q4", selected_option_ids=["q4-o1"]),
        ],
        skipped_question_ids=[],
        total_questions_count=4,
        now=now,
    )

    # Zero LLM calls used for extraction
    assert spy_llm.calls == 0

    stored_by_key = {m.memory_key: m for m in fake_session.memories}
    # Only the learning pace stays global; answers about one learning domain are goal-scoped.
    style_key = f"preference:learning_style:goal:{goal_1.id}"
    assert set(stored_by_key) == {
        style_key,
        f"preference:desired_depth:goal:{goal_1.id}",
        "constraint:learning_pace",
        f"background:prior_knowledge:goal:{goal_1.id}",
    }
    for row in stored_by_key.values():
        assert row.epistemic_level == "EXPLICIT"
        assert row.status == "CONFIRMED"
        assert float(row.confidence) == 1.0

    # Verify OBSERVED update cannot downgrade EXPLICIT memory
    await memory_adapter.upsert_memory_and_mastery_feedback(
        user_id,
        memories=[
            {
                "memory_key": style_key,
                "category": "PREFERENCE",
                "epistemic_level": "OBSERVED",
                "confidence": 0.75,
                "status": "PENDING",
                "value": {"summary": "50% lý thuyết"},
            },
            {
                "memory_key": f"weekly_review:{uuid7()}:2026-11-08",
                "category": "BEHAVIOR",
                "epistemic_level": "OBSERVED",
                "confidence": 0.85,
                "status": "PENDING",
                "value": {"summary": "Đã hoàn thành thực hành tuần 1"},
            },
        ],
    )
    assert stored_by_key[style_key].epistemic_level == "EXPLICIT"
    assert stored_by_key[style_key].status == "CONFIRMED"
    assert "70% thực hành" in stored_by_key[style_key].value["summary"]

    # Next Goal: the global learning pace is reused (never re-asked), but goal 1's domain answers
    # (learning style, prior knowledge, desired depth) and execution evidence must NOT be treated as
    # known for an unrelated goal 2 (real-run finding: Python facts suppressed Japanese questions).
    gen_uc = GenerateClarificationQuestionsUseCase(
        goal_repo=goal_repo,  # type: ignore[arg-type]
        quota_facade=_DummyQuota(),
        llm_provider=StubLLMAdapter(),
        uow=_FakeUoW(),  # type: ignore[arg-type]
        learner_memory_port=memory_adapter,
        workflow_repo=wf_repo,  # type: ignore[arg-type]
    )
    gen_res = await gen_uc.execute(user_id=user_id, goal_id=goal_2.id, now=now)
    gaps_by_dim = {g["dimension"]: g for g in gen_res.information_gaps}
    assert gaps_by_dim["TIME_COMMITMENT"]["status"] == "KNOWN"
    for dim in ("LEARNING_PREFERENCE", "DESIRED_DEPTH", "PRIOR_KNOWLEDGE", "PRACTICAL_EXPERIENCE"):
        assert gaps_by_dim[dim]["provenance"] != "SYSTEM_OBSERVED", dim
    asked_dims = {q.diagnostic_dimension for q in gen_res.questions}
    assert "TIME_COMMITMENT" not in asked_dims


def test_5_spatio_temporal_engine_prefers_evening_peak_and_falls_back_when_evening_occupied() -> (
    None
):
    """Verify Mode B prefers EVENING peak slot for PRACTICE/PROJECT tasks when free, and falls back to MORNING when EVENING is full."""
    d0 = date(2026, 11, 2)  # Monday
    availability = AvailabilityConfigurationDTO(
        mode="MODE_B",
        daily_quota_minutes={"monday": 240},
        default_daily_quota_minutes=240,
        availability_slots=(
            AvailabilitySlotDTO(day_of_week="monday", start_time="08:00", end_time="10:00"),
            AvailabilitySlotDTO(day_of_week="monday", start_time="19:00", end_time="21:00"),
        ),
        disabled_weekdays=frozenset(
            {"tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}
        ),
        timezone="Asia/Ho_Chi_Minh",
    )
    practice_task = [
        {
            "task_id": "t_practice_1",
            "milestone_id": "m1",
            "title": "Thực hành viết integration test với SQLAlchemy Async",
            "task_type": "PRACTICE",
            "estimated_minutes": 60,
        }
    ]

    # 1. Both morning (08:00-10:00) and evening (19:00-21:00) open -> chooses EVENING (19:00)
    res_free = SpatioTemporalRuleEngine.allocate_task_sessions_with_diagnostics(
        practice_task,
        availability,
        start_date=d0,
        target_date=d0,
        preferred_session_minutes=60,
        peak_productivity_slots={"preferred_periods": ["EVENING"]},
    )
    assert res_free.feasibility_verdict == "VERIFIED_FEASIBLE"
    assert len(res_free.schedule_blocks) == 1
    assert "T19:00:00" in str(res_free.schedule_blocks[0]["scheduled_start"])

    # 2. Evening slot (19:00-21:00) fully occupied -> seamlessly falls back to MORNING (08:00-09:00)
    evening_busy = [
        ExistingScheduledTaskDTO(
            task_id=uuid7(),
            roadmap_id=uuid7(),
            milestone_id=uuid7(),
            title="Existing Evening Commitment",
            estimated_minutes=120,
            scheduled_date=d0,
            scheduled_start=datetime.fromisoformat("2026-11-02T19:00:00+07:00"),
            scheduled_end=datetime.fromisoformat("2026-11-02T21:00:00+07:00"),
            status="TODO",
        )
    ]
    res_fallback = SpatioTemporalRuleEngine.allocate_task_sessions_with_diagnostics(
        practice_task,
        availability,
        start_date=d0,
        target_date=d0,
        existing_tasks=evening_busy,
        preferred_session_minutes=60,
        peak_productivity_slots={"preferred_periods": ["EVENING"]},
    )
    assert res_fallback.feasibility_verdict == "VERIFIED_FEASIBLE"
    assert len(res_fallback.schedule_blocks) == 1
    assert "T08:00:00" in str(res_fallback.schedule_blocks[0]["scheduled_start"])
