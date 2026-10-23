"""Learner memory must be scoped per goal (real-run finding: Python-goal memories leaked into a
Japanese-goal plan and made the clarifier skip prior-knowledge questions)."""

from uuid import uuid4

from src.account.domain.services.learner_memory_scope import (
    GOAL_SCOPED_KEY_BASES,
    goal_scoped_memory_key,
    is_goal_scoped_memory_key,
    memory_in_scope,
    resolve_memory_scope,
)

GOAL_A, GOAL_B = uuid4(), uuid4()
ROADMAP_A, MILESTONE_A = uuid4(), uuid4()


def test_goal_scoped_keys_embed_goal_id() -> None:
    key = goal_scoped_memory_key("background:prior_knowledge", GOAL_A)
    assert key == f"background:prior_knowledge:goal:{GOAL_A}"
    assert resolve_memory_scope(key, {}).goal_id == GOAL_A
    assert is_goal_scoped_memory_key("background:prior_knowledge")
    assert is_goal_scoped_memory_key("preference:desired_depth")
    assert is_goal_scoped_memory_key("preference:learning_style")
    assert not is_goal_scoped_memory_key("constraint:learning_pace")


def test_legacy_unscoped_key_uses_goal_id_from_value() -> None:
    ref = resolve_memory_scope("background:prior_knowledge", {"goal_id": str(GOAL_A)})
    assert ref.goal_id == GOAL_A and not ref.is_global


def test_learning_pace_stays_global_even_with_goal_in_value() -> None:
    ref = resolve_memory_scope("constraint:learning_pace", {"goal_id": str(GOAL_A)})
    assert ref.is_global
    assert memory_in_scope(ref, goal_id=GOAL_B)


def test_learning_style_is_goal_scoped_because_options_are_domain_specific() -> None:
    # Real run: a Japanese goal's "JLPT grammar + listening" style overwrote the Python goal's.
    legacy = resolve_memory_scope("preference:learning_style", {"goal_id": str(GOAL_A)})
    assert memory_in_scope(legacy, goal_id=GOAL_A)
    assert not memory_in_scope(legacy, goal_id=GOAL_B)


def test_prove_mode_and_weekly_review_bind_to_milestone_and_roadmap() -> None:
    prove = resolve_memory_scope(f"prove_mode:milestone:{MILESTONE_A}", {})
    weekly = resolve_memory_scope(f"weekly_review:{ROADMAP_A}:2026-12-06", {})
    assert prove.milestone_id == MILESTONE_A
    assert weekly.roadmap_id == ROADMAP_A

    assert memory_in_scope(prove, goal_id=GOAL_A, milestone_ids={MILESTONE_A})
    assert memory_in_scope(weekly, goal_id=GOAL_A, roadmap_ids={ROADMAP_A})
    assert not memory_in_scope(prove, goal_id=GOAL_B)
    assert not memory_in_scope(weekly, goal_id=GOAL_B, roadmap_ids={uuid4()})


def test_roadmap_id_in_value_binds_prove_memory_even_without_milestone_list() -> None:
    ref = resolve_memory_scope(
        f"prove_mode:milestone:{MILESTONE_A}", {"roadmap_id": str(ROADMAP_A)}
    )
    assert memory_in_scope(ref, goal_id=GOAL_A, roadmap_ids={ROADMAP_A})


def test_other_goal_memory_is_excluded() -> None:
    ref = resolve_memory_scope(goal_scoped_memory_key("preference:desired_depth", GOAL_A), {})
    assert memory_in_scope(ref, goal_id=GOAL_A)
    assert not memory_in_scope(ref, goal_id=GOAL_B)


def test_goal_scoped_key_without_any_goal_reference_is_excluded() -> None:
    ref = resolve_memory_scope("background:practical_experience", {"summary": "x"})
    assert ref.is_unbound
    assert not memory_in_scope(ref, goal_id=GOAL_A)


def test_unknown_keys_and_malformed_ids_are_treated_as_global() -> None:
    assert resolve_memory_scope("interaction:tone", {}).is_global
    ref = resolve_memory_scope("weekly_review:not-a-uuid:2026", {"roadmap_id": "bad"})
    assert ref.is_global


def test_public_key_contract_matches_domain_parser() -> None:
    from src.account import public_api

    assert public_api.GOAL_SCOPED_MEMORY_KEY_BASES == GOAL_SCOPED_KEY_BASES
    for base in public_api.GOAL_SCOPED_MEMORY_KEY_BASES:
        key = public_api.goal_scoped_memory_key(base, GOAL_A)
        assert key == goal_scoped_memory_key(base, GOAL_A)
        assert public_api.is_goal_scoped_memory_key(key)
        assert resolve_memory_scope(key, {}).goal_id == GOAL_A
