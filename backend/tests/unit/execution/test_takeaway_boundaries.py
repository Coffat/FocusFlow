"""FR-SESSION-002: exact copy-overlap and distinct-word decision boundaries."""

import pytest

from src.execution.domain.services.takeaway_guard import TakeawayGuard

_WORDS = (
    "alpha bravo cedar delta ember forest garden harbor island jungle "
    "kernel lemon meadow nectar ocean planet quartz river silver timber"
).split()


@pytest.mark.parametrize(("copied", "valid"), [(16, True), (17, False), (18, False)])
def test_copy_overlap_boundary(copied: int, valid: bool) -> None:
    """WB-TAKEAWAY: 16/20=80% accepts; 17/20=85% rejects (not rounded input)."""
    result = TakeawayGuard.evaluate(" ".join(_WORDS), task_title=" ".join(_WORDS[:copied]))
    assert result.is_valid is valid
    assert result.token_overlap_ratio == copied / 20
    assert result.distinct_word_count == 20


@pytest.mark.parametrize(("count", "valid"), [(5, False), (6, True), (7, True)])
def test_distinct_word_boundary_without_length_confounder(count: int, valid: bool) -> None:
    # Each reflection is >30 chars, so only the six-word rule changes the verdict.
    words = [
        "coroutine",
        "transaction",
        "isolation",
        "validation",
        "scheduling",
        "invariant",
        "rollback",
    ]
    result = TakeawayGuard.evaluate(" ".join(words[:count]), task_title="unrelated")
    assert result.distinct_word_count == count
    assert result.is_valid is valid
