from __future__ import annotations

from src.evaluation.domain.services import (
    QuantitativeFaithfulnessValidator,
    sanitize_technical_jargon,
)
from src.evaluation.domain.services.review_insights import (
    Bottleneck,
    Trend,
    build_insights,
    contradicts_trend,
    evaluate_action_followup,
    followup_rate_pct,
    merge_llm_action_items,
    propose_action_items,
)


def test_insights_trend_and_bottleneck_priority() -> None:
    assert (
        build_insights({"week_over_week_delta_pct": -25, "completed_minutes": 120}).trend
        is Trend.DOWN
    )
    assert (
        build_insights({"week_over_week_delta_pct": 5, "completed_minutes": 120}).trend
        is Trend.FLAT
    )
    assert build_insights({"completed_minutes": 0}).bottleneck is Bottleneck.NO_PRACTICE
    overdue = build_insights(
        {"completed_minutes": 90, "overdue_tasks_count": 2, "adherence_rate_pct": 40}
    )
    assert overdue.bottleneck is Bottleneck.OVERDUE  # overdue outranks low adherence
    remediation = build_insights(
        {"completed_minutes": 90, "adherence_rate_pct": 90, "proofs_needs_review_count": 1}
    )
    assert remediation.bottleneck is Bottleneck.PENDING_REMEDIATION


def test_action_items_are_measurable_and_target_the_bottleneck() -> None:
    summary = {"completed_minutes": 100, "planned_minutes": 300, "overdue_tasks_count": 3}
    items = propose_action_items(summary, build_insights(summary))
    assert items[0]["metric_key"] == "overdue_tasks_count"
    assert items[0]["target_value"] == 0 and items[0]["comparator"] == "<="
    minutes = next(i for i in items if i["metric_key"] == "completed_minutes")
    assert 100 < minutes["target_value"] <= 300  # realistic step up, never above plan
    assert len(items) <= 2


def test_followup_auto_scores_metrics_and_uses_learner_marks_for_free_text() -> None:
    previous = [
        {
            "id": "a_overdue",
            "text": "Hết quá hạn",
            "metric_key": "overdue_tasks_count",
            "target_value": 0,
        },
        {
            "id": "a_minutes",
            "text": "300 phút",
            "metric_key": "completed_minutes",
            "target_value": 300,
        },
        {"id": "a_llm_1", "text": "Viết takeaway mỗi buổi", "metric_key": None},
        {"id": "a_llm_2", "text": "Ngủ sớm", "metric_key": None},
    ]
    followup = evaluate_action_followup(
        previous, {"overdue_tasks_count": 0, "completed_minutes": 240}, {"a_llm_1": True}
    )
    assert [f["status"] for f in followup] == ["AUTO_MET", "AUTO_MISSED", "DONE", "UNREPORTED"]
    assert followup_rate_pct(followup) == 50.0
    assert followup_rate_pct([]) is None


def test_merge_keeps_measurable_first_and_dedupes_llm_text() -> None:
    det = [
        {
            "id": "a_overdue",
            "text": "Xử lý hết 2 nhiệm vụ đang quá hạn.",
            "metric_key": "overdue_tasks_count",
        }
    ]
    merged = merge_llm_action_items(
        det, ["- Xử lý hết 2 nhiệm vụ đang quá hạn.", "Ôn lại flashcard", "", "A", "B"]
    )
    assert [m["id"] for m in merged] == ["a_overdue", "a_llm_2", "a_llm_4"]


def test_praise_rejected_only_when_trend_is_down() -> None:
    assert contradicts_trend("Bạn đã tiến bộ rõ rệt tuần này!", Trend.DOWN)
    assert not contradicts_trend("Bạn đã tiến bộ rõ rệt tuần này!", Trend.UP)
    assert not contradicts_trend("Thời lượng học giảm, hãy sắp lại lịch.", Trend.DOWN)


def test_faithfulness_allows_percentage_equivalents_and_sanitizes_jargon() -> None:
    # avg_mastery_score = 0.5554 -> 55.5% and 56% are both faithful
    matched_dec, total_dec = QuantitativeFaithfulnessValidator.score_faithfulness(
        "Mức độ thành thạo trung bình đạt 55.5% (làm tròn 56%).",
        [0.5554],
    )
    assert (matched_dec, total_dec) == (2, 2)

    raw = (
        "Trạng thái NO_PRACTICE, mức NOVICE đến PROFICIENT (0.5554), "
        "cam kết AUTO_MET và AUTO_MISSED, thực hiện Prove Mode (UC-20) cùng Domino Shift (UC-21) theo SRL."
    )
    cleaned = sanitize_technical_jargon(raw)
    for forbidden in (
        "NO_PRACTICE",
        "NOVICE",
        "PROFICIENT",
        "0.5554",
        "AUTO_MET",
        "AUTO_MISSED",
        "Prove Mode",
        "Domino Shift",
        "UC-20",
        "UC-21",
        "SRL",
    ):
        assert forbidden not in cleaned
    assert "55.5%" in cleaned
    assert "kiểm tra kiến thức" in cleaned
