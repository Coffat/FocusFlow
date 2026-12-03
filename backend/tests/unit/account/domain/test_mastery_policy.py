from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from src.account.domain.services.mastery_policy import (
    MasteryEvidence,
    MasteryLevel,
    MasteryPolicy,
    MasteryPolicyConfig,
)

NOW = datetime(2026, 12, 3, 9, 0, tzinfo=UTC)


def test_first_evidence_sets_score_and_schedules_first_box() -> None:
    state = MasteryPolicy().apply(None, MasteryEvidence(score=0.8), now=NOW)
    assert state.score == 0.8
    assert state.evidence_count == 1
    assert state.consecutive_passes == 1
    assert state.review_interval_days == 1
    assert state.next_review_at == NOW + timedelta(days=1)
    # One good result is not mastery: needs spaced confirmation.
    assert state.level is MasteryLevel.PROFICIENT


def test_single_high_score_cannot_reach_mastered_without_spaced_repetition() -> None:
    policy = MasteryPolicy()
    first = policy.apply(None, MasteryEvidence(score=1.0), now=NOW)
    assert first.level is MasteryLevel.PROFICIENT
    second = policy.apply(first, MasteryEvidence(score=1.0), now=NOW + timedelta(days=1))
    assert second.level is MasteryLevel.MASTERED
    assert second.review_interval_days == 3


def test_failure_resets_box_counts_mistakes_and_reviews_tomorrow() -> None:
    policy = MasteryPolicy()
    good = policy.apply(None, MasteryEvidence(score=0.9), now=NOW)
    good = policy.apply(good, MasteryEvidence(score=0.9), now=NOW)
    failed = policy.apply(
        good,
        MasteryEvidence(score=0.3, mistake_categories=("concept_misconception", "BOGUS")),
        now=NOW,
    )
    assert failed.consecutive_passes == 0
    assert failed.review_interval_days == 1
    assert failed.mistake_pattern_summary == {"CONCEPT_MISCONCEPTION": 1}
    assert failed.level is not MasteryLevel.MASTERED


def test_retake_spam_cannot_erase_history_in_one_attempt() -> None:
    policy = MasteryPolicy()
    state = policy.apply(None, MasteryEvidence(score=0.2), now=NOW)
    for _ in range(3):
        state = policy.apply(state, MasteryEvidence(score=0.2), now=NOW)
    after_lucky = policy.apply(state, MasteryEvidence(score=1.0), now=NOW)
    assert after_lucky.score < 0.75  # one lucky pass does not jump to PROFICIENT


def test_invalid_config_and_evidence_rejected() -> None:
    with pytest.raises(ValueError):
        MasteryPolicyConfig(min_new_weight=0)
    with pytest.raises(ValueError):
        MasteryEvidence(score=1.5)


@settings(max_examples=100, derandomize=True)
@given(st.lists(st.floats(min_value=0, max_value=1, allow_nan=False), min_size=1, max_size=12))
def test_score_stays_bounded_between_min_and_max_evidence(scores: list[float]) -> None:
    policy = MasteryPolicy()
    state = None
    for value in scores:
        state = policy.apply(state, MasteryEvidence(score=value), now=NOW)
    assert state is not None
    assert min(scores) - 1e-4 <= state.score <= max(scores) + 1e-4
    assert state.evidence_count == len(scores)
    assert state.next_review_at is not None and state.next_review_at > NOW
