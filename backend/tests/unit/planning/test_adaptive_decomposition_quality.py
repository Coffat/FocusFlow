from datetime import UTC, datetime
from types import SimpleNamespace

from uuid6 import uuid7

from src.planning.application.services.learning_quality import (
    FeasibilityStatus,
    assess_schedule_feasibility,
    validate_adaptive_milestones,
    validate_task_coverage,
)
from src.planning.domain.models.knowledge_concept import (
    ConceptPrerequisiteEdge,
    ConceptPrerequisiteGraph,
    PrerequisiteRelationType,
)
from src.planning.domain.models.milestone import Milestone, validate_milestone_sequence


def test_adaptive_milestones_accept_one_and_more_than_seven() -> None:
    now = datetime.now(UTC)
    roadmap_id = uuid7()
    one = [Milestone(roadmap_id=roadmap_id, title="M1", created_at=now, updated_at=now)]
    many = [
        Milestone(
            roadmap_id=roadmap_id,
            sequence_order=index,
            title=f"M{index}",
            created_at=now,
            updated_at=now,
        )
        for index in range(1, 13)
    ]
    validate_milestone_sequence(one, enforce_ai_bounds=True)
    validate_milestone_sequence(many, enforce_ai_bounds=True)


def test_adaptive_milestone_gate_requires_quality_fields_not_fixed_count() -> None:
    valid = [
        {
            "sequence_order": index,
            "title": f"Chặng {index}",
            "learning_outcomes": [f"M{index}-O1"],
            "completion_criteria": "Hoàn thành bài thực hành đạt yêu cầu.",
            "estimated_effort_minutes": 120,
        }
        for index in range(1, 10)
    ]
    assert validate_adaptive_milestones(valid) == []
    codes = {
        v.rule_code for v in validate_adaptive_milestones([{**valid[0], "learning_outcomes": []}])
    }
    assert "MISSING_LEARNING_OUTCOMES" in codes


def test_task_coverage_detects_missing_outcome_and_concept() -> None:
    milestone = Milestone(
        roadmap_id=uuid7(),
        title="Python nền tảng",
        learning_outcomes=("Viết chương trình", "Kiểm thử chương trình"),
        required_concepts=("pytest",),
    )
    tasks = [
        {
            "milestone_id": str(milestone.id),
            "title": "Viết chương trình đầu tiên",
            "learning_objective": "Viết chương trình CLI.",
            "completion_criteria": "CLI chạy đúng.",
            "covered_outcome_ids": ["M1-O1"],
            "concept_ids": ["python"],
            "estimated_minutes": 60,
        }
    ]
    codes = {v.rule_code for v in validate_task_coverage(tasks, [milestone])}
    assert codes == {"MILESTONE_OUTCOMES_NOT_COVERED", "REQUIRED_CONCEPTS_NOT_COVERED"}


def test_feasibility_boundaries() -> None:
    tasks_24 = [
        {"estimated_minutes": 24, "scheduled_date": "2026-11-15"},
        {"estimated_minutes": 76, "scheduled_date": None},
    ]
    tasks_25 = [
        {"estimated_minutes": 25, "scheduled_date": "2026-11-15"},
        {"estimated_minutes": 75, "scheduled_date": None},
    ]
    tasks_100 = [{"estimated_minutes": 100, "scheduled_date": "2026-11-15"}]
    assert (
        assess_schedule_feasibility(tasks_24, available_minutes=24).status
        is FeasibilityStatus.INFEASIBLE
    )
    assert (
        assess_schedule_feasibility(tasks_25, available_minutes=25).status
        is FeasibilityStatus.PARTIAL
    )
    assert (
        assess_schedule_feasibility(tasks_100, available_minutes=100).status
        is FeasibilityStatus.FEASIBLE
    )


def test_master_python_beginner_blueprint_covers_full_scope_without_count_cap() -> None:
    concepts = (
        "syntax",
        "data-structures",
        "oop",
        "typing",
        "standard-library",
        "testing",
        "packaging",
        "concurrency",
        "database",
        "web",
        "capstone",
    )
    blueprint = [
        {
            "sequence_order": index,
            "title": concept,
            "learning_outcomes": [f"M{index}-O1"],
            "completion_criteria": f"Hoàn thành sản phẩm kiểm chứng {concept}",
            "estimated_effort_minutes": 180,
            "required_concepts": [concept],
        }
        for index, concept in enumerate(concepts, start=1)
    ]
    assert len(blueprint) > 7
    assert validate_adaptive_milestones(blueprint) == []
    assert {item["required_concepts"][0] for item in blueprint} == set(concepts)


def test_validate_adaptive_milestones_detects_duplicate_required_concept_across_milestones() -> (
    None
):
    milestones = [
        {
            "sequence_order": 1,
            "title": "Chặng 1: Cú pháp Python",
            "learning_outcomes": ["M1-O1"],
            "completion_criteria": "Viết 3 script CLI chạy đúng.",
            "estimated_effort_minutes": 120,
            "required_concepts": ["py-syntax-variables", "py-control-flow-functions"],
        },
        {
            "sequence_order": 2,
            "title": "Chặng 2: Lập trình Hướng đối tượng",
            "learning_outcomes": ["M2-O1"],
            "completion_criteria": "Xây dựng class có dataclass & pytest.",
            "estimated_effort_minutes": 150,
            "required_concepts": ["  PY-CONTROL-FLOW-FUNCTIONS  ", "py-oop-dataclasses"],
        },
    ]
    violations = validate_adaptive_milestones(milestones)
    dup_violations = [v for v in violations if v.rule_code == "DUPLICATE_REQUIRED_CONCEPT"]
    assert len(dup_violations) == 1
    assert "py-control-flow-functions" in dup_violations[0].expected_bound


def test_validate_adaptive_milestones_detects_prerequisite_order_inversion() -> None:
    graph_domain = ConceptPrerequisiteGraph(
        requested_concept_ids=("fastapi-routing-pydantic",),
        nodes=(),
        edges=(
            ConceptPrerequisiteEdge(
                source_concept_id="fastapi-routing-pydantic",
                prerequisite_concept_id="py-oop-dataclasses",
                relation_type=PrerequisiteRelationType.REQUIRES,
            ),
            ConceptPrerequisiteEdge(
                source_concept_id="py-oop-dataclasses",
                prerequisite_concept_id="optional-style-guide",
                relation_type=PrerequisiteRelationType.RECOMMENDED_BEFORE,
            ),
        ),
        unresolved_ids=(),
    )
    inverted = [
        {
            "sequence_order": 1,
            "title": "Chặng 1: FastAPI Routing",
            "learning_outcomes": ["M1-O1"],
            "completion_criteria": "Tạo CRUD endpoint.",
            "estimated_effort_minutes": 120,
            "required_concepts": ["fastapi-routing-pydantic"],
        },
        {
            "sequence_order": 2,
            "title": "Chặng 2: OOP & Dataclasses",
            "learning_outcomes": ["M2-O1"],
            "completion_criteria": "Viết model domain.",
            "estimated_effort_minutes": 120,
            "required_concepts": ["py-oop-dataclasses", "optional-style-guide"],
        },
    ]
    violations = validate_adaptive_milestones(inverted, prerequisite_graphs=[graph_domain])
    inv_violations = [v for v in violations if v.rule_code == "PREREQUISITE_ORDER_INVERSION"]
    assert len(inv_violations) == 1
    assert "py-oop-dataclasses" in inv_violations[0].expected_bound
    assert "fastapi-routing-pydantic" in inv_violations[0].expected_bound

    # Valid order (prerequisite in M1, target in M2) passes cleanly
    valid_order = [
        {**inverted[1], "sequence_order": 1, "required_concepts": ["py-oop-dataclasses"]},
        {**inverted[0], "sequence_order": 2, "required_concepts": ["fastapi-routing-pydantic"]},
    ]
    assert validate_adaptive_milestones(valid_order, prerequisite_graphs=[graph_domain]) == []

    # Also supports edge objects with `prerequisite_concept_key` / `concept_key`
    graph_key_style = SimpleNamespace(
        edges=[
            SimpleNamespace(
                relation_type="REQUIRES",
                prerequisite_concept_key="sql-basics",
                concept_key="sqlalchemy-async",
            )
        ]
    )
    inverted_key_style = [
        {
            "sequence_order": 1,
            "title": "Chặng 1: SQLAlchemy Async",
            "learning_outcomes": ["M1-O1"],
            "completion_criteria": "Viết async repository.",
            "estimated_effort_minutes": 120,
            "required_concepts": ["sqlalchemy-async"],
        },
        {
            "sequence_order": 2,
            "title": "Chặng 2: SQL Cơ bản",
            "learning_outcomes": ["M2-O1"],
            "completion_criteria": "Viết SELECT/JOIN.",
            "estimated_effort_minutes": 90,
            "required_concepts": ["sql-basics"],
        },
    ]
    key_violations = validate_adaptive_milestones(
        inverted_key_style, prerequisite_graphs=[graph_key_style]
    )
    assert [v.rule_code for v in key_violations] == ["PREREQUISITE_ORDER_INVERSION"]
