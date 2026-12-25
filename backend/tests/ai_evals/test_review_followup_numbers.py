from datetime import UTC, date, datetime
from uuid import uuid4

import pytest

from src.evaluation.application.dtos.intelligence import WeeklyReviewResponseDTO
from tests.ai_evals.five_layer.auditors import _audit_periodic_review_core


@pytest.mark.parametrize(("cited", "faithful"), [(393, True), (999, False)])
def test_only_measured_followup_numbers_are_faithful(cited: int, faithful: bool) -> None:
    review = WeeklyReviewResponseDTO(
        id=uuid4(),
        roadmap_id=uuid4(),
        period_start=date(2026, 12, 14),
        period_end=date(2026, 12, 20),
        quantitative_summary={"completed_minutes": 420, "has_sufficient_data": True},
        strengths_feedback=f"Bạn học 420 phút, vượt mục tiêu {cited} phút.",
        bottlenecks_feedback="Không có.",
        action_recommendations="Giữ nhịp học.",
        user_reflection_payload={},
        generated_at=datetime(2026, 12, 20, tzinfo=UTC),
        action_followup=[{"id": "a_minutes", "target_value": 393, "actual_value": 420.0}],
    )

    assert _audit_periodic_review_core(review)["faithful"] is faithful
