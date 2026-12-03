"""Goal-scoped learner memory in the planning AI context (real-run regression).

A learner with a Python goal and a Japanese goal had the Python goal's prior knowledge,
desired depth, Prove Mode result and pandas masteries injected into the Japanese plan prompt.
"""

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest

from src.account.infrastructure.adapters.learner_profile_query_adapter import (
    LearnerProfileQueryAdapter,
)
from src.account.infrastructure.orm.learner_memory_orm import (
    LearnerMemoryItemORM,
)
from src.account.public_api import ConceptMasterySnapshotDTO, LearnerMemoryScope
from src.planning.application.services.harness_support import (
    build_goal_memory_scope,
    load_planning_harness_context_inputs,
)
from tests.unit.planning.test_personalization_harness_e2e import _InMemoryAsyncSession

USER = uuid4()
PY_GOAL, JP_GOAL = uuid4(), uuid4()
PY_ROADMAP, PY_MILESTONE = uuid4(), uuid4()


def _mem(key: str, value: dict[str, Any], confidence: float = 1.0) -> LearnerMemoryItemORM:
    now = datetime(2026, 12, 3, tzinfo=UTC)
    return LearnerMemoryItemORM(
        id=uuid4(),
        user_id=USER,
        memory_key=key,
        value=value,
        category="KNOWLEDGE",
        epistemic_level="EXPLICIT" if confidence == 1.0 else "OBSERVED",
        confidence=confidence,
        sample_size=1,
        evidence=[],
        observation_started_at=now,
        observation_ended_at=now,
        status="CONFIRMED" if confidence == 1.0 else "PENDING",
        created_at=now,
        updated_at=now,
    )


def _seeded_adapter(extra_python_memories: int = 0) -> LearnerProfileQueryAdapter:
    session = _InMemoryAsyncSession()
    session.memories.extend(
        [
            _mem(
                "preference:learning_style", {"summary": "Thích thực hành", "goal_id": str(PY_GOAL)}
            ),
            _mem("constraint:learning_pace", {"summary": "Tối 1.5h", "goal_id": str(PY_GOAL)}),
            _mem(f"background:prior_knowledge:goal:{PY_GOAL}", {"summary": "Biết Python cơ bản"}),
            _mem("preference:desired_depth", {"summary": "Viết script", "goal_id": str(PY_GOAL)}),
            _mem(f"background:prior_knowledge:goal:{JP_GOAL}", {"summary": "Chưa biết Hiragana"}),
            _mem(f"prove_mode:milestone:{PY_MILESTONE}", {"summary": "pandas 11%"}, 0.9),
            _mem(f"weekly_review:{PY_ROADMAP}:2026-12-06", {"summary": "4 phiên"}, 0.85),
        ]
        + [
            _mem(f"background:practical_experience:goal:{PY_GOAL}{i}", {"summary": "x"})
            for i in range(extra_python_memories)
        ]
    )
    return LearnerProfileQueryAdapter(session)  # type: ignore[arg-type]


def _summaries(items: list[Any]) -> set[str]:
    return {i.memory_value for i in items}


@pytest.mark.asyncio
async def test_other_goal_memories_are_excluded_from_japanese_goal() -> None:
    items = await _seeded_adapter().list_active_memory_items(
        USER, limit=8, scope=LearnerMemoryScope(goal_id=JP_GOAL)
    )
    assert _summaries(items) == {"Tối 1.5h", "Chưa biết Hiragana"}


@pytest.mark.asyncio
async def test_goal_sees_its_own_facts_and_roadmap_evidence() -> None:
    items = await _seeded_adapter().list_active_memory_items(
        USER,
        limit=8,
        scope=LearnerMemoryScope(
            goal_id=PY_GOAL,
            roadmap_ids=frozenset({PY_ROADMAP}),
            milestone_ids=frozenset({PY_MILESTONE}),
        ),
    )
    assert _summaries(items) == {
        "Tối 1.5h",
        "Thích thực hành",
        "Biết Python cơ bản",
        "Viết script",
        "pandas 11%",
        "4 phiên",
    }


@pytest.mark.asyncio
async def test_scope_filter_is_applied_before_limit() -> None:
    adapter = _seeded_adapter(extra_python_memories=20)
    items = await adapter.list_active_memory_items(
        USER, limit=2, scope=LearnerMemoryScope(goal_id=JP_GOAL)
    )
    assert _summaries(items) == {"Tối 1.5h", "Chưa biết Hiragana"}


@pytest.mark.asyncio
async def test_unscoped_call_keeps_legacy_behaviour() -> None:
    items = await _seeded_adapter().list_active_memory_items(USER, limit=20)
    assert len(items) == 7


def test_build_goal_memory_scope_collects_milestones_and_concepts() -> None:
    m1 = SimpleNamespace(id=PY_MILESTONE, required_concepts=["pandas-groupby", "numpy"])
    m2 = SimpleNamespace(id=uuid4(), required_concepts=["numpy", " "])
    scope, concepts = build_goal_memory_scope(
        goal_id=PY_GOAL, roadmap_ids=[PY_ROADMAP], milestones=[m1, m2]
    )
    assert scope.goal_id == PY_GOAL and scope.roadmap_ids == {PY_ROADMAP}
    assert scope.milestone_ids == {m1.id, m2.id}
    assert set(concepts) == {f"milestone:{m1.id}", f"milestone:{m2.id}", "pandas-groupby", "numpy"}


class _SpyMemoryPort:
    def __init__(self) -> None:
        self.scope: LearnerMemoryScope | None = None
        self.mastery_calls: list[list[str] | None] = []

    async def list_active_memory_items(
        self, user_id: UUID, limit: int = 20, *, scope: LearnerMemoryScope | None = None
    ) -> list[Any]:
        self.scope = scope
        return []

    async def list_concept_masteries(
        self, user_id: UUID, concept_ids: list[str] | None = None
    ) -> list[ConceptMasterySnapshotDTO]:
        self.mastery_calls.append(concept_ids)
        return [
            ConceptMasterySnapshotDTO(
                user_id=user_id,
                concept_id=c,
                mastery_score=0.5,
                status="DEVELOPING",
                evidence_count=1,
            )
            for c in concept_ids or ["pandas-groupby", "hiragana"]
        ]


@pytest.mark.asyncio
async def test_new_goal_without_milestones_loads_no_masteries() -> None:
    spy = _SpyMemoryPort()
    inputs = await load_planning_harness_context_inputs(
        user_id=USER,
        goal_id=JP_GOAL,
        query_text="",
        learner_memory_port=spy,  # type: ignore[arg-type]
    )
    assert spy.scope == LearnerMemoryScope(goal_id=JP_GOAL)
    assert spy.mastery_calls == []
    assert inputs.concept_masteries == ()


@pytest.mark.asyncio
async def test_masteries_are_limited_to_goal_concepts() -> None:
    spy = _SpyMemoryPort()
    milestone = SimpleNamespace(id=PY_MILESTONE, required_concepts=["pandas-groupby"])
    inputs = await load_planning_harness_context_inputs(
        user_id=USER,
        goal_id=PY_GOAL,
        query_text="",
        roadmap_ids=(PY_ROADMAP,),
        milestones=[milestone],
        learner_memory_port=spy,  # type: ignore[arg-type]
    )
    assert spy.mastery_calls == [[f"milestone:{PY_MILESTONE}", "pandas-groupby"]]
    assert {m.concept_id for m in inputs.concept_masteries} == {
        f"milestone:{PY_MILESTONE}",
        "pandas-groupby",
    }
