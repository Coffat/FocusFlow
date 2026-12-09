"""Unit & integration tests for the Deterministic Pedagogy Linter (Hard fail-closed vs Soft advisory)."""

from __future__ import annotations

import time
import unicodedata
from datetime import UTC, date, datetime
from statistics import median
from typing import Any
from uuid import UUID

import pytest
from uuid6 import uuid7

from src.account.public_api import (
    AvailabilitySnapshotDTO,
    ConceptMasterySnapshotDTO,
    LearnerMemoryItemSnapshotDTO,
    LearnerProfileDTO,
)
from src.planning.application.ports.milestone_checkpoint_port import (
    InMemoryMilestoneCheckpointStore,
    MilestoneDecompositionOutcome,
    deserialize_outcome,
    serialize_outcome,
)
from src.planning.application.services.milestone_scoped_decomposer import (
    MilestoneScopedTaskDecomposer,
)
from src.planning.application.services.pedagogy_linter import (
    lint_milestone_pedagogy,
    lint_task_pedagogy,
)
from src.planning.application.services.validation_gate.orchestrator import (
    ProposalValidationGateOrchestrator,
)
from src.planning.application.use_cases.milestone_use_cases import (
    ExecuteMilestoneGenerationUseCase,
)
from src.planning.application.use_cases.proposal_generation_use_cases import (
    ExecuteScheduleProposalGenerationUseCase,
)
from src.planning.application.use_cases.proposal_management_use_cases import (
    UpdateScheduleProposalUseCase,
)
from src.planning.domain.models.goal import Goal, GoalStatus
from src.planning.domain.models.milestone import Milestone, MilestoneStatus
from src.planning.domain.models.roadmap import Roadmap, RoadmapStatus
from src.planning.domain.models.schedule import ScheduleProposal, ScheduleProposalStatus
from src.planning.domain.services.validation_types import AvailabilityConfigurationDTO
from src.shared_kernel.application.llm_port import LLMGenerationResult
from src.shared_kernel.infrastructure.sse.job_store import InMemorySseJobStore
from tests.helpers.llm_stubs import StubLLMAdapter


def _make_milestone(
    *,
    seq: int = 1,
    title: str = "Nền tảng FastAPI và Pydantic",
    description: str = "Xây dựng API chuẩn với FastAPI và validate dữ liệu bằng Pydantic v2.",
    outcomes: tuple[str, ...] = ("Thiết kế router CRUD và kiểm thử unit test",),
    required_concepts: tuple[str, ...] = ("fastapi-routing", "pydantic-validation"),
    effort: int = 120,
    roadmap_id: UUID | None = None,
) -> Milestone:
    return Milestone(
        id=uuid7(),
        roadmap_id=roadmap_id or uuid7(),
        sequence_order=seq,
        title=title,
        description=description,
        learning_outcomes=outcomes,
        completion_criteria="Chạy xanh toàn bộ unit test của cột mốc.",
        estimated_effort_minutes=effort,
        required_concepts=required_concepts,
        status=MilestoneStatus.APPROVED,
    )


def _make_task(
    milestone_id: UUID | str,
    *,
    task_id: str = "T1",
    title: str = "Xây dựng router CRUD với FastAPI",
    task_type: str = "PRACTICE",
    learning_objective: str = "Thiết kế và triển khai đầy đủ endpoint CRUD.",
    completion_criteria: str = "Viết 4 endpoint CRUD và chạy pytest pass 100%.",
    concept_ids: list[str] | None = None,
    covered_outcome_ids: list[str] | None = None,
    estimated_minutes: int = 60,
    scheduled_date: str | None = None,
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "task_id": task_id,
        "milestone_id": str(milestone_id),
        "title": title,
        "description": "Thực hành triển khai nhiệm vụ học tập.",
        "task_type": task_type,
        "learning_objective": learning_objective,
        "completion_criteria": completion_criteria,
        "concept_ids": concept_ids if concept_ids is not None else ["fastapi-routing"],
        "covered_outcome_ids": covered_outcome_ids
        if covered_outcome_ids is not None
        else ["M1-O1"],
        "resource_ids": [],
        "estimated_minutes": estimated_minutes,
    }
    if scheduled_date is not None:
        item["scheduled_date"] = scheduled_date
    return item


# =====================================================================
# 1. MILESTONE_PACING_SKEW tests
# =====================================================================


def test_milestone_pacing_skew_skips_when_fewer_than_four_milestones() -> None:
    milestones = [
        {"sequence_order": 1, "title": "M1", "estimated_effort_minutes": 800},
        {"sequence_order": 2, "title": "M2", "estimated_effort_minutes": 100},
        {"sequence_order": 3, "title": "M3", "estimated_effort_minutes": 100},
    ]
    res = lint_milestone_pedagogy(milestones)
    assert res.hard_violations == ()
    assert res.advisory_warnings == ()


def test_milestone_pacing_skew_soft_advisory_at_55_percent_and_hard_at_70_percent() -> None:
    # 55% skew -> soft advisory only, 0 hard violation
    soft_milestones = [
        {"sequence_order": 1, "title": "Cốt lõi Backend", "estimated_effort_minutes": 550},
        {"sequence_order": 2, "title": "CSDL", "estimated_effort_minutes": 150},
        {"sequence_order": 3, "title": "Kiểm thử", "estimated_effort_minutes": 150},
        {"sequence_order": 4, "title": "Triển khai", "estimated_effort_minutes": 150},
    ]
    soft_res = lint_milestone_pedagogy(soft_milestones)
    assert soft_res.hard_violations == ()
    assert len(soft_res.advisory_warnings) == 1
    assert "chiếm" in soft_res.advisory_warnings[0]
    assert "PEDAGOGY_ADVISORY" not in soft_res.advisory_warnings[0]

    # 70% skew -> hard violation, 0 advisory
    hard_milestones = [
        {"sequence_order": 1, "title": "Cốt lõi Backend", "estimated_effort_minutes": 700},
        {"sequence_order": 2, "title": "CSDL", "estimated_effort_minutes": 100},
        {"sequence_order": 3, "title": "Kiểm thử", "estimated_effort_minutes": 100},
        {"sequence_order": 4, "title": "Triển khai", "estimated_effort_minutes": 100},
    ]
    hard_res = lint_milestone_pedagogy(hard_milestones)
    assert len(hard_res.hard_violations) == 1
    assert hard_res.hard_violations[0].rule_code == "MILESTONE_PACING_SKEW"
    assert hard_res.hard_violations[0].task_index == 0
    assert hard_res.advisory_warnings == ()

    # Balanced (25% each) -> clean
    balanced = [
        {"sequence_order": i, "title": f"M{i}", "estimated_effort_minutes": 250}
        for i in range(1, 5)
    ]
    bal_res = lint_milestone_pedagogy(balanced)
    assert bal_res.hard_violations == ()
    assert bal_res.advisory_warnings == ()


# =====================================================================
# 2. NEAR_DUPLICATE_TASK tests
# =====================================================================


def test_near_duplicate_task_flags_stopword_paraphrase_and_caps_at_three() -> None:
    ms = _make_milestone()
    tasks = [
        _make_task(ms.id, task_id="T1", title="Học về lập trình bất đồng bộ Asyncio"),
        _make_task(ms.id, task_id="T2", title="Tìm hiểu lập trình bất đồng bộ Asyncio cơ bản"),
        _make_task(ms.id, task_id="T3", title="Học lập trình bất đồng bộ Asyncio cho người mới"),
        _make_task(ms.id, task_id="T4", title="Bài tập tìm hiểu lập trình bất đồng bộ Asyncio"),
        _make_task(ms.id, task_id="T5", title="Tìm hiểu về lập trình bất đồng bộ Asyncio"),
    ]
    res = lint_task_pedagogy(tasks, [ms])
    dup_violations = [v for v in res.hard_violations if v.rule_code == "NEAR_DUPLICATE_TASK"]
    assert 1 <= len(dup_violations) <= 3
    assert len(dup_violations) == 3


def test_near_duplicate_task_exempts_numbered_series_and_distinct_titles() -> None:
    ms = _make_milestone()
    tasks = [
        _make_task(ms.id, task_id="T1", title="FastAPI Routing và Dependency Injection - Phần 1"),
        _make_task(ms.id, task_id="T2", title="FastAPI Routing và Dependency Injection - Phần 2"),
        _make_task(ms.id, task_id="T3", title="Lab 1: Truy vấn PostgreSQL nâng cao"),
        _make_task(ms.id, task_id="T4", title="Lab 2: Truy vấn PostgreSQL nâng cao"),
        _make_task(ms.id, task_id="T5", title="Part 1: React Hooks Architecture"),
        _make_task(ms.id, task_id="T6", title="Part 2: React Hooks Architecture"),
        _make_task(ms.id, task_id="T7", title="Module 1: Thiết kế Schema"),
        _make_task(ms.id, task_id="T8", title="Module 2: Thiết kế Schema"),
        _make_task(ms.id, task_id="T9", title="Bước 1: Đóng gói Docker Container"),
        _make_task(ms.id, task_id="T10", title="Bước 2: Đóng gói Docker Container"),
    ]
    res = lint_task_pedagogy(tasks, [ms])
    dup_violations = [v for v in res.hard_violations if v.rule_code == "NEAR_DUPLICATE_TASK"]
    assert dup_violations == []


# =====================================================================
# 3. VAGUE_COMPLETION_CRITERIA tests
# =====================================================================


def test_vague_completion_criteria_flags_short_and_passive_without_measurable_signal() -> None:
    ms = _make_milestone()
    tasks = [
        _make_task(ms.id, task_id="T1", title="Khởi tạo dự án", completion_criteria="Xong bài"),
        _make_task(
            ms.id,
            task_id="T2",
            title="Lý thuyết bất đồng bộ",
            completion_criteria="Hiểu rõ và nắm vững các khái niệm cơ bản về cơ chế bất đồng bộ.",
        ),
        _make_task(
            ms.id,
            task_id="T3",
            title="Giới thiệu hệ điều hành",
            completion_criteria="Understand and familiarize with core operating system concepts.",
        ),
    ]
    res = lint_task_pedagogy(tasks, [ms])
    vague = [v for v in res.hard_violations if v.rule_code == "VAGUE_COMPLETION_CRITERIA"]
    assert [v.task_index for v in vague] == [0, 1, 2]


def test_vague_completion_criteria_zero_false_positives_across_academic_domains() -> None:
    ms = _make_milestone()
    tasks = [
        _make_task(
            ms.id,
            task_id="T1",
            title="Lập trình thuật toán sắp xếp",
            completion_criteria="Hiểu rõ nguyên lý và viết code QuickSort chạy pass 5 test case.",
        ),
        _make_task(
            ms.id,
            task_id="T2",
            title="Luật Dân sự: Giao dịch vô hiệu",
            completion_criteria="Phân tích bản án dân sự mẫu và lập luận phản biện 2 điểm tranh chấp.",
        ),
        _make_task(
            ms.id,
            task_id="T3",
            title="Kinh tế vĩ mô: Chính sách tiền tệ",
            completion_criteria="So sánh tác động lãi suất theo mô hình IS-LM bằng bảng tóm tắt.",
        ),
        _make_task(
            ms.id,
            task_id="T4",
            title="IELTS Speaking Part 2",
            completion_criteria="Ghi âm bài nói 2 phút và tự kiểm lỗi phát âm theo checklist.",
        ),
        _make_task(
            ms.id,
            task_id="T5",
            title="Triết học phương Tây cổ đại",
            completion_criteria="Trình bày đề cương phản biện quan điểm của Plato và Aristotle.",
        ),
        _make_task(
            ms.id,
            task_id="T6",
            title="Y khoa: Chẩn đoán phân biệt",
            completion_criteria="Đối chiếu triệu chứng lâm sàng của 2 ca bệnh và lập bảng chẩn đoán.",
        ),
    ]
    res = lint_task_pedagogy(tasks, [ms])
    vague = [v for v in res.hard_violations if v.rule_code == "VAGUE_COMPLETION_CRITERIA"]
    assert vague == []


# =====================================================================
# 4. WEAKNESS_NOT_COVERED tests
# =====================================================================


def test_weakness_not_covered_scoped_to_milestone_and_ignores_other_domains() -> None:
    user_id = uuid7()
    ms = _make_milestone(
        title="Đệ quy và Cấu trúc cây nhị phân trong Python",
        description="Ôn luyện đệ quy Python và duyệt cây nhị phân.",
        required_concepts=("python-recursion", "binary-tree"),
    )
    weak_in_domain = ConceptMasterySnapshotDTO(
        user_id=user_id,
        concept_id="python-recursion",
        concept_name="Đệ quy Python",
        mastery_score=0.35,
        status="NEEDS_REINFORCEMENT",
        evidence_count=2,
    )
    weak_unrelated_domain = ConceptMasterySnapshotDTO(
        user_id=user_id,
        concept_id="macro-keynes",
        concept_name="Kinh tế vĩ mô Keynes",
        mastery_score=0.25,
        status="NEEDS_REINFORCEMENT",
        evidence_count=1,
    )
    raw_milestone_uuid_weak = ConceptMasterySnapshotDTO(
        user_id=user_id,
        concept_id=f"milestone:{ms.id}",
        concept_name="",
        mastery_score=0.20,
        status="NEEDS_REINFORCEMENT",
        evidence_count=1,
    )
    strong_in_domain = ConceptMasterySnapshotDTO(
        user_id=user_id,
        concept_id="binary-tree",
        concept_name="Cây nhị phân",
        mastery_score=0.85,
        status="MASTERED",
        evidence_count=4,
    )

    # Task only covers binary-tree, missing weak concept "Đệ quy Python"
    tasks_missing_weakness = [
        _make_task(
            ms.id,
            task_id="T1",
            title="Triển khai duyệt cây nhị phân theo chiều rộng",
            learning_objective="Cài đặt thuật toán BFS trên cây nhị phân.",
            completion_criteria="Viết hàm duyệt BFS và chạy pass 4 test case.",
            concept_ids=["binary-tree"],
        )
    ]
    res_missing = lint_task_pedagogy(
        tasks_missing_weakness,
        [ms],
        concept_masteries=[
            weak_in_domain,
            weak_unrelated_domain,
            raw_milestone_uuid_weak,
            strong_in_domain,
        ],
    )
    weakness_violations = [
        v for v in res_missing.hard_violations if v.rule_code == "WEAKNESS_NOT_COVERED"
    ]
    assert len(weakness_violations) == 1
    assert "Đệ quy Python" in weakness_violations[0].expected_bound

    # Adding a task covering the weak concept resolves the violation
    tasks_with_reinforcement = [
        *tasks_missing_weakness,
        _make_task(
            ms.id,
            task_id="T2",
            title="Luyện tập củng cố đệ quy Python qua bài toán chia để trị",
            learning_objective="Khắc phục lỗi tràn ngăn xếp khi viết hàm đệ quy Python.",
            completion_criteria="Giải 3 bài tập đệ quy Python và chạy pass toàn bộ test.",
            concept_ids=["python-recursion"],
        ),
    ]
    res_covered = lint_task_pedagogy(
        tasks_with_reinforcement,
        [ms],
        concept_masteries=[
            weak_in_domain,
            weak_unrelated_domain,
            raw_milestone_uuid_weak,
            strong_in_domain,
        ],
    )
    assert [v for v in res_covered.hard_violations if v.rule_code == "WEAKNESS_NOT_COVERED"] == []


# =====================================================================
# 5. PREFERENCE_MISMATCH (Hard) vs THEORY_HEAVY_BALANCE (Soft Advisory)
# =====================================================================


def test_theory_heavy_law_subject_emits_soft_advisory_only_without_hands_on_preference() -> None:
    ms = _make_milestone(title="Luật Hiến pháp và Nhà nước pháp quyền")
    tasks = [
        _make_task(
            ms.id,
            task_id=f"T{i}",
            title=f"Chuyên đề luật hiến pháp chương {i}",
            task_type="THEORY",
            completion_criteria=f"Tóm tắt và lập bảng phân tích 3 nguyên tắc chương {i}.",
        )
        for i in range(1, 5)
    ]
    res = lint_task_pedagogy(tasks, [ms])
    assert res.hard_violations == ()
    assert len(res.advisory_warnings) == 1
    assert "lý thuyết" in res.advisory_warnings[0].lower()
    assert "PEDAGOGY_ADVISORY" not in res.advisory_warnings[0]


def test_explicit_hands_on_preference_mismatch_triggers_hard_violation() -> None:
    user_id = uuid7()
    ms = _make_milestone()
    hands_on_pref = LearnerMemoryItemSnapshotDTO(
        id=uuid7(),
        user_id=user_id,
        category="PREFERENCE",
        memory_key="learning_style",
        memory_value="Tôi thích học thực hành hands-on qua project và bài tập coding.",
        confidence=0.95,
        source_workflow="CLARIFICATION",
        status="CONFIRMED",
    )
    theory_only_tasks = [
        _make_task(
            ms.id,
            task_id=f"T{i}",
            title=f"Đọc tài liệu kiến trúc phần mềm chuyên đề {i}",
            task_type="THEORY",
            completion_criteria=f"Tóm tắt sơ đồ kiến trúc của chuyên đề {i}.",
        )
        for i in range(1, 5)
    ]
    res_mismatch = lint_task_pedagogy(theory_only_tasks, [ms], memory_items=[hands_on_pref])
    assert [v.rule_code for v in res_mismatch.hard_violations] == ["PREFERENCE_MISMATCH"]
    assert res_mismatch.advisory_warnings == ()

    # With >= 30% PRACTICE/PROJECT -> passes cleanly
    balanced_tasks = [
        *theory_only_tasks[:2],
        _make_task(
            ms.id,
            task_id="T3",
            title="Xây dựng API mẫu áp dụng kiến trúc Hexagonal",
            task_type="PROJECT",
            completion_criteria="Triển khai 2 endpoint mẫu và chạy pass toàn bộ test.",
        ),
    ]
    res_ok = lint_task_pedagogy(balanced_tasks, [ms], memory_items=[hands_on_pref])
    assert res_ok.hard_violations == ()

    # Explicit theory-first preference excludes hands-on check -> soft advisory only
    theory_pref = LearnerMemoryItemSnapshotDTO(
        id=uuid7(),
        user_id=user_id,
        category="PREFERENCE",
        memory_key="learning_style",
        memory_value="Ưu tiên lý thuyết trước khi làm project",
        confidence=0.9,
        source_workflow="CLARIFICATION",
        status="CONFIRMED",
    )
    res_theory_pref = lint_task_pedagogy(theory_only_tasks, [ms], memory_items=[theory_pref])
    assert res_theory_pref.hard_violations == ()
    assert any("lý thuyết" in w.lower() for w in res_theory_pref.advisory_warnings)


# =====================================================================
# 6. Integration: MilestoneScopedTaskDecomposer retry + advisories + checkpoint
# =====================================================================


def test_checkpoint_serialization_preserves_advisory_warnings() -> None:
    ms = _make_milestone()
    outcome = MilestoneDecompositionOutcome(
        milestone=ms,
        tasks=(_make_task(ms.id),),
        dependencies=(),
        prompt_tokens=100,
        completion_tokens=50,
        thinking_tokens=0,
        attempts_used=1,
        advisory_warnings=("PEDAGOGY_ADVISORY[THEORY_HEAVY_BALANCE]: test",),
    )
    serialized = serialize_outcome(outcome)
    restored = deserialize_outcome(serialized, milestone=ms)
    assert restored.advisory_warnings == ("PEDAGOGY_ADVISORY[THEORY_HEAVY_BALANCE]: test",)


@pytest.mark.asyncio
async def test_milestone_scoped_decomposer_retries_on_hard_pedagogy_and_surfaces_advisories() -> (
    None
):
    user_id = uuid7()
    roadmap_id = uuid7()
    goal = Goal(
        id=uuid7(),
        user_id=user_id,
        title="Luật Kinh tế Việt Nam",
        raw_description="Tìm hiểu và phân tích pháp luật kinh tế doanh nghiệp.",
        prior_knowledge_level="BEGINNER",
        status=GoalStatus.ACTIVE,
    )
    roadmap = Roadmap(
        id=roadmap_id,
        user_id=user_id,
        goal_id=goal.id,
        title="Lộ trình Luật Kinh tế",
        description="Lộ trình học pháp luật doanh nghiệp.",
        start_date=date(2026, 11, 2),
        target_date=date(2026, 11, 30),
        status=RoadmapStatus.INITIALIZED,
    )
    ms = _make_milestone(
        seq=1,
        roadmap_id=roadmap_id,
        title="Pháp luật về hợp đồng kinh doanh",
        description="Nghiên cứu điều kiện hiệu lực và chế tài hợp đồng thương mại.",
        outcomes=("Phân tích điều kiện hiệu lực hợp đồng",),
        required_concepts=("contract-law",),
        effort=180,
    )

    class _PedagogyRetryLLM(StubLLMAdapter):
        def __init__(self) -> None:
            super().__init__()
            self.calls = 0

        async def generate_structured(self, *args: Any, **kwargs: Any) -> LLMGenerationResult:
            del args, kwargs
            self.calls += 1
            if self.calls == 1:
                # Attempt 1 violates VAGUE_COMPLETION_CRITERIA (passive/short)
                return LLMGenerationResult(
                    payload={
                        "tasks": [
                            _make_task(
                                ms.id,
                                task_id="T1",
                                title="Khái niệm hợp đồng thương mại",
                                task_type="THEORY",
                                completion_criteria="Hiểu rõ khái niệm cơ bản về hợp đồng thương mại.",
                                concept_ids=["contract-law"],
                                covered_outcome_ids=["M1-O1"],
                                estimated_minutes=60,
                            ),
                            _make_task(
                                ms.id,
                                task_id="T2",
                                title="Điều kiện hiệu lực của hợp đồng",
                                task_type="THEORY",
                                completion_criteria="Đọc qua lý thuyết.",
                                concept_ids=["contract-law"],
                                covered_outcome_ids=["M1-O1"],
                                estimated_minutes=60,
                            ),
                            _make_task(
                                ms.id,
                                task_id="T3",
                                title="Chế tài vi phạm hợp đồng kinh doanh",
                                task_type="THEORY",
                                completion_criteria="Lập bảng so sánh 4 loại chế tài vi phạm hợp đồng.",
                                concept_ids=["contract-law"],
                                covered_outcome_ids=["M1-O1"],
                                estimated_minutes=60,
                            ),
                        ],
                        "dependencies": [],
                    },
                    prompt_tokens=100,
                    output_tokens=60,
                    thinking_tokens=0,
                    model_id="stub-pedagogy",
                )
            # Attempt 2 fixes completion_criteria; remains THEORY-heavy (valid for Law) -> soft advisory
            return LLMGenerationResult(
                payload={
                    "tasks": [
                        _make_task(
                            ms.id,
                            task_id="T1",
                            title="Khái niệm và chủ thể hợp đồng thương mại",
                            task_type="THEORY",
                            completion_criteria="Tóm tắt 4 đặc điểm pháp lý của hợp đồng thương mại.",
                            concept_ids=["contract-law"],
                            covered_outcome_ids=["M1-O1"],
                            estimated_minutes=60,
                        ),
                        _make_task(
                            ms.id,
                            task_id="T2",
                            title="Điều kiện hiệu lực của hợp đồng kinh doanh",
                            task_type="THEORY",
                            completion_criteria="Phân tích 2 tình huống hợp đồng vô hiệu theo luật.",
                            concept_ids=["contract-law"],
                            covered_outcome_ids=["M1-O1"],
                            estimated_minutes=60,
                        ),
                        _make_task(
                            ms.id,
                            task_id="T3",
                            title="Chế tài vi phạm hợp đồng kinh doanh",
                            task_type="THEORY",
                            completion_criteria="Lập bảng so sánh 4 loại chế tài vi phạm hợp đồng.",
                            concept_ids=["contract-law"],
                            covered_outcome_ids=["M1-O1"],
                            estimated_minutes=60,
                        ),
                    ],
                    "dependencies": [],
                },
                prompt_tokens=120,
                output_tokens=80,
                thinking_tokens=0,
                model_id="stub-pedagogy",
            )

    llm = _PedagogyRetryLLM()
    cp_store = InMemoryMilestoneCheckpointStore()
    decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=llm,
        enable_tier3_judge=False,
        checkpoint_store=cp_store,
        user_id=user_id,
        goal_id=goal.id,
        roadmap_id=roadmap_id,
    )
    avail = AvailabilityConfigurationDTO(
        mode="MODE_A",
        daily_quota_minutes={
            "monday": 120,
            "tuesday": 120,
            "wednesday": 120,
            "thursday": 120,
            "friday": 120,
            "saturday": 180,
            "sunday": 180,
        },
        default_daily_quota_minutes=120,
    )
    learner_profile = LearnerProfileDTO(user_id=user_id, opt_session_minutes=60)

    result = await decomposer.decompose_and_validate(
        goal=goal,
        roadmap=roadmap,
        milestones=[ms],
        availability=avail,
        learner_profile=learner_profile,
        start_date=date(2026, 11, 2),
        max_milestone_retries=1,
        reference_date=date(2026, 11, 2),
    )

    assert result.is_valid is True
    assert llm.calls == 2
    assert result.attempts_used == 2
    assert any(
        v["rule_code"] == "VAGUE_COMPLETION_CRITERIA"
        for entry in result.retry_history
        for v in entry["violations"]
    )
    assert any("lý thuyết" in w.lower() for w in result.advisory_warnings)
    assert any(
        "lý thuyết" in w.lower()
        for w in result.validated_proposal_data.get("advisory_warnings", [])
    )

    # Second run hits checkpoint and still preserves advisory_warnings without another LLM call
    result_cached = await decomposer.decompose_and_validate(
        goal=goal,
        roadmap=roadmap,
        milestones=[ms],
        availability=avail,
        learner_profile=learner_profile,
        start_date=date(2026, 11, 2),
        max_milestone_retries=1,
        reference_date=date(2026, 11, 2),
    )
    assert llm.calls == 2
    assert any(
        "lý thuyết" in w.lower()
        for w in result_cached.validated_proposal_data.get("advisory_warnings", [])
    )


# =====================================================================
# 7. Integration: Monolithic orchestrator retry on pedagogy + advisory
# =====================================================================


@pytest.mark.asyncio
async def test_monolithic_orchestrator_retries_on_weakness_and_preference_mismatch() -> None:
    user_id = uuid7()
    ms = _make_milestone(
        title="Python Asyncio và Coroutine",
        description="Thực hành bất đồng bộ với asyncio event loop.",
        outcomes=("Viết chương trình bất đồng bộ với asyncio",),
        required_concepts=("python-asyncio",),
        effort=180,
    )
    weak_concept = ConceptMasterySnapshotDTO(
        user_id=user_id,
        concept_id="asyncio-event-loop",
        concept_name="Asyncio Event Loop",
        mastery_score=0.40,
        status="NEEDS_REINFORCEMENT",
        evidence_count=2,
    )
    hands_on_pref = LearnerMemoryItemSnapshotDTO(
        id=uuid7(),
        user_id=user_id,
        category="PREFERENCE",
        memory_key="study_style",
        memory_value="Học thực hành hands-on qua bài tập coding",
        confidence=0.9,
        source_workflow="CLARIFICATION",
        status="CONFIRMED",
    )

    attempt_1_bad = {
        "tasks": [
            _make_task(
                ms.id,
                task_id="T1",
                title="Tổng quan lập trình đồng thời",
                task_type="THEORY",
                completion_criteria="Tóm tắt 3 khác biệt giữa tiến trình và luồng.",
                concept_ids=["python-asyncio"],
                covered_outcome_ids=["M1-O1"],
                estimated_minutes=60,
                scheduled_date="2026-11-02",
            ),
            _make_task(
                ms.id,
                task_id="T2",
                title="Cơ chế hoạt động của coroutine",
                task_type="THEORY",
                completion_criteria="Lập bảng so sánh generator và coroutine.",
                concept_ids=["python-asyncio"],
                covered_outcome_ids=["M1-O1"],
                estimated_minutes=60,
                scheduled_date="2026-11-03",
            ),
            _make_task(
                ms.id,
                task_id="T3",
                title="Kiến trúc tác vụ nền bất đồng bộ",
                task_type="THEORY",
                completion_criteria="Vẽ sơ đồ vòng đời tác vụ bất đồng bộ.",
                concept_ids=["python-asyncio"],
                covered_outcome_ids=["M1-O1"],
                estimated_minutes=60,
                scheduled_date="2026-11-04",
            ),
        ],
        "dependencies": [],
    }
    attempt_2_good = {
        "tasks": [
            _make_task(
                ms.id,
                task_id="T1",
                title="Tổng quan kiến trúc Asyncio Event Loop",
                task_type="THEORY",
                completion_criteria="Vẽ sơ đồ hoạt động của Asyncio Event Loop.",
                concept_ids=["python-asyncio"],
                covered_outcome_ids=["M1-O1"],
                estimated_minutes=60,
                scheduled_date="2026-11-02",
            ),
            _make_task(
                ms.id,
                task_id="T2",
                title="Lập trình bài tập củng cố Asyncio Event Loop",
                task_type="PRACTICE",
                completion_criteria="Viết 3 coroutine gọi API song song chạy pass unit test.",
                concept_ids=["python-asyncio"],
                covered_outcome_ids=["M1-O1"],
                estimated_minutes=60,
                scheduled_date="2026-11-03",
            ),
            _make_task(
                ms.id,
                task_id="T3",
                title="Dự án nhỏ thu thập dữ liệu bất đồng bộ",
                task_type="PROJECT",
                completion_criteria="Hoàn thành script async gather xử lý 10 tác vụ không lỗi.",
                concept_ids=["python-asyncio"],
                covered_outcome_ids=["M1-O1"],
                estimated_minutes=60,
                scheduled_date="2026-11-04",
            ),
        ],
        "dependencies": [],
    }

    llm = StubLLMAdapter(canned_responses=[attempt_1_bad, attempt_2_good])
    orchestrator = ProposalValidationGateOrchestrator(llm_provider=llm, enable_tier3_judge=False)
    avail = AvailabilityConfigurationDTO(mode="MODE_A", default_daily_quota_minutes=120)

    res = await orchestrator.generate_and_validate_proposal_with_retry(
        system_prompt="sys",
        user_prompt="usr",
        response_schema=None,
        availability=avail,
        valid_milestone_ids={ms.id},
        milestones=[ms],
        memory_items=[hands_on_pref],
        concept_masteries=[weak_concept],
        max_retries=2,
        start_date=date(2026, 11, 2),
        current_roadmap_target_date=date(2026, 11, 30),
    )

    assert res.is_valid is True
    assert res.attempts_used == 2
    retried_codes = {v["rule_code"] for v in res.retry_history[0]["violations"]}
    assert "PREFERENCE_MISMATCH" in retried_codes
    assert "WEAKNESS_NOT_COVERED" in retried_codes


# =====================================================================
# 8. Integration: MilestoneUseCase pacing skew + Proposal telemetry hooks
# =====================================================================


class _FakeUoW:
    async def __aenter__(self) -> _FakeUoW:
        return self

    async def __aexit__(self, *args: Any) -> None:
        del args

    async def commit(self) -> None:
        pass

    async def rollback(self) -> None:
        pass

    def collect_events_from(self, *args: Any) -> None:
        del args


@pytest.mark.asyncio
async def test_milestone_generation_retries_hard_skew_and_saves_soft_skew_advisory() -> None:
    user_id = uuid7()
    goal = Goal(
        id=uuid7(),
        user_id=user_id,
        title="Backend Python",
        raw_description="Xây dựng backend Python từ đầu.",
        prior_knowledge_level="BEGINNER",
        status=GoalStatus.ACTIVE,
    )
    roadmap = Roadmap(
        id=uuid7(),
        user_id=user_id,
        goal_id=goal.id,
        title="Lộ trình Backend Python",
        start_date=date(2026, 11, 2),
        target_date=date(2026, 12, 30),
        status=RoadmapStatus.INITIALIZED,
    )

    def _ms_payload(efforts: list[int]) -> dict[str, Any]:
        return {
            "milestones": [
                {
                    "sequence_order": idx,
                    "title": f"Cột mốc {idx}",
                    "description": f"Nội dung cột mốc {idx}",
                    "learning_outcomes": [f"Đạt chuẩn đầu ra cột mốc {idx}"],
                    "completion_criteria": f"Hoàn thành bài kiểm tra cột mốc {idx}",
                    "estimated_effort_minutes": effort,
                    "required_concepts": [f"concept-{idx}"],
                }
                for idx, effort in enumerate(efforts, start=1)
            ],
            "scope_summary": "FULL_SCOPE",
            "deferred_scope": [],
        }

    # Attempt 1: 70% skew (hard violation -> retry); Attempt 2: 55% skew (passes + soft advisory)
    llm = StubLLMAdapter(
        canned_responses=[
            _ms_payload([700, 100, 100, 100]),
            _ms_payload([550, 150, 150, 150]),
        ]
    )
    sse = InMemorySseJobStore()
    job_id = uuid7()
    res_id = uuid7()
    await sse.create_job(
        job_id=job_id,
        user_id=user_id,
        roadmap_id=roadmap.id,
        reservation_id=res_id,
        job_type="MILESTONE_GEN",
        operation=f"MILESTONE_GEN:{roadmap.id}",
    )

    saved_roadmap: list[Roadmap] = []

    class _GoalRepo:
        async def get_by_id(self, gid: UUID) -> Goal | None:
            return goal if gid == goal.id else None

    class _RoadmapRepo:
        async def get_by_id_for_user(self, rid: UUID, uid: UUID) -> Roadmap | None:
            return roadmap if rid == roadmap.id and uid == user_id else None

        async def list_by_user_id(self, uid: UUID, status: str | None = None) -> list[Roadmap]:
            del uid, status
            return []

        async def save(self, r: Roadmap) -> Roadmap:
            saved_roadmap.append(r)
            return r

    class _MilestoneRepo:
        async def save_many(self, rid: UUID, items: list[Milestone]) -> list[Milestone]:
            del rid
            return items

    class _Quota:
        async def commit_reservation(self, *args: Any, **kwargs: Any) -> None:
            del args, kwargs

        async def release_reservation(self, *args: Any, **kwargs: Any) -> None:
            del args, kwargs

    uc = ExecuteMilestoneGenerationUseCase(
        goal_repo=_GoalRepo(),  # type: ignore[arg-type]
        roadmap_repo=_RoadmapRepo(),  # type: ignore[arg-type]
        milestone_repo=_MilestoneRepo(),  # type: ignore[arg-type]
        quota_facade=_Quota(),  # type: ignore[arg-type]
        llm_provider=llm,
        sse_job_store=sse,
        uow=_FakeUoW(),  # type: ignore[arg-type]
    )

    await uc.execute(
        job_id=job_id,
        user_id=user_id,
        roadmap_id=roadmap.id,
        reservation_id=res_id,
        max_retries=2,
        now=datetime(2026, 11, 2, 8, 0, tzinfo=UTC),
    )

    assert saved_roadmap
    advisories = saved_roadmap[-1].planning_metadata.get("advisory_warnings", [])
    assert any("chiếm" in w for w in advisories)
    assert all("PEDAGOGY_ADVISORY" not in w for w in advisories)


@pytest.mark.asyncio
async def test_proposal_generation_sets_original_proposal_data_and_update_increments_edit_count() -> (
    None
):
    user_id = uuid7()
    roadmap_id = uuid7()
    goal = Goal(
        id=uuid7(),
        user_id=user_id,
        title="Python Fundamentals",
        raw_description="Học Python căn bản.",
        prior_knowledge_level="BEGINNER",
        status=GoalStatus.ACTIVE,
    )
    roadmap = Roadmap(
        id=roadmap_id,
        user_id=user_id,
        goal_id=goal.id,
        title="Lộ trình Python",
        start_date=date(2026, 11, 2),
        target_date=date(2026, 11, 30),
        status=RoadmapStatus.INITIALIZED,
    )
    ms = _make_milestone(
        seq=1,
        roadmap_id=roadmap_id,
        title="Cú pháp Python cơ bản",
        outcomes=("Viết script CLI đơn giản",),
        required_concepts=("python-syntax",),
        effort=60,
    )

    canned_proposal = {
        "tasks": [
            _make_task(
                ms.id,
                task_id="T1",
                title="Viết script CLI bằng Python",
                task_type="PRACTICE",
                completion_criteria="Chạy script CLI xử lý 3 tham số dòng lệnh thành công.",
                concept_ids=["python-syntax"],
                covered_outcome_ids=["M1-O1"],
                estimated_minutes=60,
            )
        ],
        "dependencies": [],
    }
    llm = StubLLMAdapter(canned_responses=[canned_proposal])
    sse = InMemorySseJobStore()
    job_id = uuid7()
    res_id = uuid7()
    await sse.create_job(
        job_id=job_id,
        user_id=user_id,
        roadmap_id=roadmap_id,
        reservation_id=res_id,
        job_type="SCHEDULE_PROPOSAL_GEN",
        operation=f"SCHEDULE_PROPOSAL_GEN:{roadmap_id}",
    )

    stored_proposals: dict[UUID, ScheduleProposal] = {}

    class _ProposalRepo:
        async def get_by_id(self, pid: UUID) -> ScheduleProposal | None:
            return stored_proposals.get(pid)

        async def list_by_roadmap_id(self, rid: UUID) -> list[ScheduleProposal]:
            return [p for p in stored_proposals.values() if p.roadmap_id == rid]

        async def discard_existing_drafts(self, rid: UUID, now: datetime) -> int:
            del rid, now
            return 0

        async def save(self, p: ScheduleProposal) -> ScheduleProposal:
            stored_proposals[p.id] = p
            return p

    class _GoalRepo:
        async def get_by_id(self, gid: UUID) -> Goal | None:
            return goal if gid == goal.id else None

    class _RoadmapRepo:
        async def get_by_id_for_user(self, rid: UUID, uid: UUID) -> Roadmap | None:
            return roadmap if rid == roadmap.id and uid == user_id else None

        async def list_by_user_id(self, uid: UUID, status: str | None = None) -> list[Roadmap]:
            del uid, status
            return []

        async def save(self, r: Roadmap) -> Roadmap:
            return r

    class _MilestoneRepo:
        async def list_by_roadmap_id(self, rid: UUID) -> list[Milestone]:
            return [ms] if rid == roadmap_id else []

    class _AvailPort:
        async def get_active_availability(self, uid: UUID) -> AvailabilitySnapshotDTO:
            return AvailabilitySnapshotDTO(
                user_id=uid,
                mode="MODE_A",
                daily_cap_minutes=120,
                weekly_capacity_minutes=840,
                daily_quota_minutes={
                    "monday": 120,
                    "tuesday": 120,
                    "wednesday": 120,
                    "thursday": 120,
                    "friday": 120,
                    "saturday": 180,
                    "sunday": 180,
                },
            )

    class _LearnerProfilePort:
        async def get_learner_profile(self, uid: UUID) -> LearnerProfileDTO:
            return LearnerProfileDTO(user_id=uid, opt_session_minutes=60)

    class _ExecSyncPort:
        async def get_tasks_for_roadmaps(self, *args: Any, **kwargs: Any) -> list[Any]:
            del args, kwargs
            return []

    class _Quota:
        async def commit_reservation(self, *args: Any, **kwargs: Any) -> None:
            del args, kwargs

        async def release_reservation(self, *args: Any, **kwargs: Any) -> None:
            del args, kwargs

    uow = _FakeUoW()
    gen_uc = ExecuteScheduleProposalGenerationUseCase(
        goal_repo=_GoalRepo(),  # type: ignore[arg-type]
        roadmap_repo=_RoadmapRepo(),  # type: ignore[arg-type]
        milestone_repo=_MilestoneRepo(),  # type: ignore[arg-type]
        proposal_repo=_ProposalRepo(),  # type: ignore[arg-type]
        availability_query_port=_AvailPort(),  # type: ignore[arg-type]
        learner_profile_port=_LearnerProfilePort(),  # type: ignore[arg-type]
        execution_sync_port=_ExecSyncPort(),  # type: ignore[arg-type]
        quota_facade=_Quota(),  # type: ignore[arg-type]
        llm_provider=llm,
        sse_job_store=sse,
        uow=uow,  # type: ignore[arg-type]
        checkpoint_store=InMemoryMilestoneCheckpointStore(),
    )

    created = await gen_uc.execute(
        job_id=job_id,
        user_id=user_id,
        roadmap_id=roadmap_id,
        reservation_id=res_id,
        now=datetime(2026, 11, 2, 8, 0, tzinfo=UTC),
        decomposer_architecture_mode="monolithic",
    )

    assert created.status == ScheduleProposalStatus.DRAFT
    assert created.user_edit_count == 0
    assert created.original_proposal_data == created.proposal_data
    assert created.original_proposal_data is not created.proposal_data

    # Edit the DRAFT proposal twice -> user_edit_count increments to 2 while original snapshot stays intact
    update_uc = UpdateScheduleProposalUseCase(
        roadmap_repo=_RoadmapRepo(),  # type: ignore[arg-type]
        milestone_repo=_MilestoneRepo(),  # type: ignore[arg-type]
        proposal_repo=_ProposalRepo(),  # type: ignore[arg-type]
        availability_query_port=_AvailPort(),  # type: ignore[arg-type]
        execution_sync_port=_ExecSyncPort(),  # type: ignore[arg-type]
        uow=uow,  # type: ignore[arg-type]
    )
    edited_task = dict(created.proposal_data["tasks"][0])
    edited_task["title"] = "Viết script CLI Python nâng cao"
    await update_uc.execute(
        user_id=user_id,
        roadmap_id=roadmap_id,
        proposal_id=created.id,
        tasks=[edited_task],
        dependencies=[],
        now=datetime(2026, 11, 2, 9, 0, tzinfo=UTC),
    )
    assert stored_proposals[created.id].user_edit_count == 1
    assert (
        stored_proposals[created.id].original_proposal_data["tasks"][0]["title"]
        == "Viết script CLI bằng Python"
    )

    edited_task_2 = dict(edited_task)
    edited_task_2["title"] = "Viết script CLI Python hoàn chỉnh"
    await update_uc.execute(
        user_id=user_id,
        roadmap_id=roadmap_id,
        proposal_id=created.id,
        tasks=[edited_task_2],
        dependencies=[],
        now=datetime(2026, 11, 2, 10, 0, tzinfo=UTC),
    )
    assert stored_proposals[created.id].user_edit_count == 2


# =====================================================================
# 9. Edge Cases & Performance (<2ms)
# =====================================================================


def test_pedagogy_linter_empty_inputs_and_dict_masteries_and_rejected_memory() -> None:
    # Empty milestones & tasks
    assert lint_milestone_pedagogy([]) == lint_task_pedagogy([], [])
    ms = _make_milestone(
        title="Truy vấn SQL nâng cao",
        description="Tối ưu truy vấn Window Functions và CTE trong PostgreSQL.",
        required_concepts=("sql-window-functions",),
    )
    assert lint_task_pedagogy([], [ms]).hard_violations == ()

    # Empty milestones with valid tasks still runs task-level rules without crashing
    short_task = [_make_task(ms.id, task_id="T1", completion_criteria="OK")]
    res_no_ms = lint_task_pedagogy(short_task, [])
    assert [v.rule_code for v in res_no_ms.hard_violations] == ["VAGUE_COMPLETION_CRITERIA"]

    # REJECTED & CANDIDATE hands-on preferences MUST NEVER trigger PREFERENCE_MISMATCH
    user_id = uuid7()
    rejected_pref = LearnerMemoryItemSnapshotDTO(
        id=uuid7(),
        user_id=user_id,
        category="PREFERENCE",
        memory_key="learning_style",
        memory_value="Tôi thích học thực hành hands-on qua project coding",
        confidence=0.9,
        source_workflow="CLARIFICATION",
        status="REJECTED",
    )
    candidate_pref = {
        "category": "PREFERENCE",
        "memory_key": "learning_style",
        "memory_value": "hands-on project practice-first",
        "status": "CANDIDATE",
    }
    theory_tasks = [
        _make_task(
            ms.id,
            task_id=f"T{i}",
            title=f"Lý thuyết tối ưu truy vấn chương {i}",
            task_type="THEORY",
            completion_criteria=f"Lập bảng phân tích 3 chỉ mục ở chương {i}.",
        )
        for i in range(1, 5)
    ]
    res_rejected = lint_task_pedagogy(
        theory_tasks, [ms], memory_items=[rejected_pref, candidate_pref]
    )
    assert res_rejected.hard_violations == ()
    assert any("lý thuyết" in w.lower() for w in res_rejected.advisory_warnings)

    # Separate CONFIRMED theory-exclusion item overrides a CONFIRMED hands-on item
    confirmed_hands_on = {
        "category": "PREFERENCE",
        "memory_key": "style",
        "memory_value": "hands-on coding",
        "status": "CONFIRMED",
    }
    confirmed_theory_exclusion = {
        "category": "PREFERENCE",
        "memory_key": "priority",
        "memory_value": "Ưu tiên lý thuyết trước",
        "status": "CONFIRMED",
    }
    res_excluded = lint_task_pedagogy(
        theory_tasks,
        [ms],
        memory_items=[confirmed_hands_on, confirmed_theory_exclusion],
    )
    assert res_excluded.hard_violations == ()

    # Dict-based concept_masteries (concept_key, mastery_score=0.0, bare milestone:<uuid>)
    dict_masteries = [
        {"concept_key": "sql-window-functions", "mastery_score": 0.0, "status": "IN_PROGRESS"},
        {
            "concept_key": f"milestone:{ms.id}",
            "mastery_score": 0.1,
            "status": "NEEDS_REINFORCEMENT",
        },
    ]
    res_dict_weak = lint_task_pedagogy(theory_tasks, [ms], concept_masteries=dict_masteries)
    weak_codes = [v for v in res_dict_weak.hard_violations if v.rule_code == "WEAKNESS_NOT_COVERED"]
    assert len(weak_codes) == 1
    assert "sql-window-functions" in weak_codes[0].expected_bound


def test_vague_criteria_nfd_vietnamese_and_concise_measurable_criteria() -> None:
    ms = _make_milestone()
    nfd_vague = unicodedata.normalize("NFD", "Hiểu rõ và nắm vững lý thuyết cơ bản.")
    nfd_measurable = unicodedata.normalize(
        "NFD", "Viết 3 hàm xử lý dữ liệu và chạy kiểm thử đạt 100%."
    )
    tasks = [
        _make_task(ms.id, task_id="T1", title="Nhiệm vụ A", completion_criteria="Pass quiz 1"),
        _make_task(ms.id, task_id="T2", title="Nhiệm vụ B", completion_criteria="Pass pytest"),
        _make_task(ms.id, task_id="T3", title="Nhiệm vụ C", completion_criteria="Đạt >= 80%"),
        _make_task(ms.id, task_id="T4", title="Nhiệm vụ D", completion_criteria=nfd_measurable),
        _make_task(ms.id, task_id="T5", title="Nhiệm vụ E", completion_criteria=nfd_vague),
        _make_task(ms.id, task_id="T6", title="Nhiệm vụ F", completion_criteria="100%"),
    ]
    res = lint_task_pedagogy(tasks, [ms])
    vague_indices = [
        v.task_index for v in res.hard_violations if v.rule_code == "VAGUE_COMPLETION_CRITERIA"
    ]
    assert vague_indices == [4, 5]


@pytest.mark.perf
def test_pedagogy_linter_performance_under_two_milliseconds() -> None:
    milestones = [
        _make_milestone(
            seq=i,
            title=f"Cột mốc kiến thức chuyên sâu {i}",
            required_concepts=(f"concept-topic-{i}",),
            effort=240,
        )
        for i in range(1, 6)
    ]
    tasks = [
        _make_task(
            milestones[i % 5].id,
            task_id=f"T{i + 1}",
            title=f"Chủ đề chuyên biệt số {i + 1} về kiến trúc hệ thống",
            task_type="PRACTICE" if i % 2 == 0 else "THEORY",
            completion_criteria=f"Viết báo cáo phân tích và chạy pass {i + 2} test case.",
            concept_ids=[f"concept-topic-{(i % 5) + 1}"],
        )
        for i in range(20)
    ]
    masteries = [
        {"concept_key": f"concept-topic-{i}", "mastery_score": 0.4, "status": "NEEDS_REINFORCEMENT"}
        for i in range(1, 6)
    ]
    memories = [
        {
            "category": "PREFERENCE",
            "memory_key": "style",
            "memory_value": "Thực hành hands-on",
            "status": "CONFIRMED",
        }
    ]

    # Coverage instrumentation changes the measurement; the gate runs perf separately.
    for _ in range(20):
        lint_task_pedagogy(tasks, milestones, memory_items=memories, concept_masteries=masteries)
    samples_ms = []
    for _ in range(200):
        start = time.perf_counter_ns()
        lint_task_pedagogy(tasks, milestones, memory_items=memories, concept_masteries=masteries)
        samples_ms.append((time.perf_counter_ns() - start) / 1_000_000)
    median_ms = median(samples_ms)
    assert median_ms < 2.0, f"Expected median <2ms per lint call, got {median_ms:.3f}ms"


@pytest.mark.asyncio
async def test_update_proposal_backfills_original_proposal_data_when_empty() -> None:
    user_id = uuid7()
    roadmap_id = uuid7()
    ms = _make_milestone(seq=1, roadmap_id=roadmap_id, effort=60)
    roadmap = Roadmap(
        id=roadmap_id,
        user_id=user_id,
        goal_id=uuid7(),
        title="Lộ trình Backfill",
        start_date=date(2026, 11, 2),
        target_date=date(2026, 11, 30),
        status=RoadmapStatus.INITIALIZED,
    )
    t_id = str(uuid7())
    initial_data = {
        "tasks": [
            _make_task(
                ms.id,
                task_id=t_id,
                title="Nhiệm vụ ban đầu",
                estimated_minutes=60,
                scheduled_date="2026-11-02",
            )
        ],
        "dependencies": [],
    }
    legacy_proposal = ScheduleProposal(
        id=uuid7(),
        roadmap_id=roadmap_id,
        user_id=user_id,
        proposal_data=initial_data,
        original_proposal_data={},  # Empty legacy snapshot
        user_edit_count=0,
        status=ScheduleProposalStatus.DRAFT,
        created_at=datetime(2026, 11, 2, 8, 0, tzinfo=UTC),
        updated_at=datetime(2026, 11, 2, 8, 0, tzinfo=UTC),
    )
    stored: dict[UUID, ScheduleProposal] = {legacy_proposal.id: legacy_proposal}

    class _RoadmapRepo:
        async def get_by_id_for_user(self, rid: UUID, uid: UUID) -> Roadmap | None:
            return roadmap if rid == roadmap_id and uid == user_id else None

        async def list_by_user_id(self, uid: UUID, status: str | None = None) -> list[Roadmap]:
            del uid, status
            return []

    class _MilestoneRepo:
        async def list_by_roadmap_id(self, rid: UUID) -> list[Milestone]:
            return [ms] if rid == roadmap_id else []

    class _ProposalRepo:
        async def get_by_id(self, pid: UUID) -> ScheduleProposal | None:
            return stored.get(pid)

        async def save(self, p: ScheduleProposal) -> ScheduleProposal:
            stored[p.id] = p
            return p

    class _AvailPort:
        async def get_active_availability(self, uid: UUID) -> AvailabilitySnapshotDTO:
            return AvailabilitySnapshotDTO(
                user_id=uid,
                mode="MODE_A",
                daily_cap_minutes=120,
                weekly_capacity_minutes=840,
                daily_quota_minutes={"monday": 120},
            )

    class _ExecSyncPort:
        async def get_tasks_for_roadmaps(self, *args: Any, **kwargs: Any) -> list[Any]:
            del args, kwargs
            return []

    update_uc = UpdateScheduleProposalUseCase(
        roadmap_repo=_RoadmapRepo(),  # type: ignore[arg-type]
        milestone_repo=_MilestoneRepo(),  # type: ignore[arg-type]
        proposal_repo=_ProposalRepo(),  # type: ignore[arg-type]
        availability_query_port=_AvailPort(),  # type: ignore[arg-type]
        execution_sync_port=_ExecSyncPort(),  # type: ignore[arg-type]
        uow=_FakeUoW(),  # type: ignore[arg-type]
    )
    edited = dict(initial_data["tasks"][0])
    edited["title"] = "Nhiệm vụ đã sửa"
    await update_uc.execute(
        user_id=user_id,
        roadmap_id=roadmap_id,
        proposal_id=legacy_proposal.id,
        tasks=[edited],
        dependencies=[],
        now=datetime(2026, 11, 2, 9, 0, tzinfo=UTC),
    )
    saved = stored[legacy_proposal.id]
    assert saved.user_edit_count == 1
    assert saved.original_proposal_data["tasks"][0]["title"] == "Nhiệm vụ ban đầu"
    assert saved.proposal_data["tasks"][0]["title"] == "Nhiệm vụ đã sửa"


def test_theory_first_phrase_with_sample_exercises_does_not_trigger_preference_mismatch() -> None:
    """Regression from exp_17 U11_IFRS_ACCOUNTING_A: reading theory first should not force hands-on."""
    ms = _make_milestone(title="IFRS Revenue Recognition")
    tasks = [
        _make_task(
            ms.id,
            task_id="T1",
            title="Phân tích nguyên tắc 5 bước của IFRS 15",
            task_type="THEORY",
            completion_criteria="Viết tóm tắt 5 bước ghi nhận doanh thu kèm 2 điều kiện cốt lõi.",
        ),
        _make_task(
            ms.id,
            task_id="T2",
            title="Chuẩn mực IFRS 16 về thuê tài sản",
            task_type="THEORY",
            completion_criteria="Lập bảng so sánh ghi nhận tài sản quyền sử dụng và nợ thuê.",
        ),
        _make_task(
            ms.id,
            task_id="T3",
            title="Đọc chuẩn mực IAS 12 về thuế thu nhập hoãn lại",
            task_type="THEORY",
            completion_criteria="Phân tích 3 trường hợp chênh lệch tạm thời chịu thuế.",
        ),
    ]
    memories = [
        {
            "category": "PREFERENCE",
            "status": "CONFIRMED",
            "memory_key": "preference:learning_style",
            "memory_value": (
                "Đọc kỹ chuẩn mực lý thuyết trước, sau đó phân tích bài tập định khoản mẫu."
            ),
        }
    ]
    result = lint_task_pedagogy(tasks, [ms], memory_items=memories)
    assert [v.rule_code for v in result.hard_violations] == []
    assert any("lý thuyết" in w.lower() for w in result.advisory_warnings)


def test_milestone_commitment_under_utilized_is_soft_advisory_only_never_hard_retry() -> None:
    """Stage 5A: Narrow 2h / 3-milestone goal with 120h (12w) commitment MUST have 0 hard violations."""
    narrow_milestones = [
        {"sequence_order": 1, "title": "Tổng quan Git Rebase", "estimated_effort_minutes": 40},
        {
            "sequence_order": 2,
            "title": "Thực hành Interactive Rebase",
            "estimated_effort_minutes": 40,
        },
        {
            "sequence_order": 3,
            "title": "Xử lý xung đột và kiểm chứng",
            "estimated_effort_minutes": 40,
        },
    ]
    res = lint_milestone_pedagogy(
        narrow_milestones,
        user_target_commitment_minutes=7200,  # 120h / 12w
        generation_strategy="FULL_SCOPE",
    )
    assert res.hard_violations == ()
    assert len(res.advisory_warnings) == 1
    assert "quỹ thời gian cam kết ban đầu" in res.advisory_warnings[0]
    assert "PEDAGOGY_ADVISORY" not in res.advisory_warnings[0]

    # FIT_CAPACITY must NOT emit commitment under-utilization advisory
    fit_res = lint_milestone_pedagogy(
        narrow_milestones,
        user_target_commitment_minutes=7200,
        generation_strategy="FIT_CAPACITY",
    )
    assert fit_res.hard_violations == ()
    assert fit_res.advisory_warnings == ()

    # Commitment below 60h (3600m) must NOT emit advisory
    small_budget_res = lint_milestone_pedagogy(
        narrow_milestones,
        user_target_commitment_minutes=3000,
        generation_strategy="FULL_SCOPE",
    )
    assert small_budget_res.hard_violations == ()
    assert small_budget_res.advisory_warnings == ()

    # Aligned broad goal (>= 50% of commitment) must NOT emit advisory
    aligned_milestones = [
        {"sequence_order": i, "title": f"Cột mốc {i}", "estimated_effort_minutes": 900}
        for i in range(1, 5)
    ]
    aligned_res = lint_milestone_pedagogy(
        aligned_milestones,
        user_target_commitment_minutes=7200,
        generation_strategy="FULL_SCOPE",
    )
    assert aligned_res.hard_violations == ()
    assert aligned_res.advisory_warnings == ()
