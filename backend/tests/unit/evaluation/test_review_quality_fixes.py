"""Reviews must keep the advisor's faithful text and set targets the learner can reach."""

from __future__ import annotations

import pytest

from src.evaluation.application.use_cases.periodic_review import _concept_label, _weekly_metrics
from src.evaluation.domain.services import QuantitativeFaithfulnessValidator as Validator
from src.evaluation.domain.services.review_insights import (
    build_insights,
    evaluate_action_followup,
    merge_llm_action_items,
    propose_action_items,
)


def test_decrease_is_faithful_without_the_minus_sign() -> None:
    assert Validator.score_faithfulness("Thời lượng học giảm 12.9%.", [-12.9]) == (1, 1)
    assert Validator.score_faithfulness("Thời lượng học giảm 13.9%.", [-12.9]) == (0, 1)


def test_one_wrong_number_drops_only_its_sentence() -> None:
    text = "Bạn đã học 270 phút. Bạn còn thiếu 999 phút. Hãy bắt đầu từ việc quá hạn."
    assert (
        Validator.keep_faithful_sentences(text, [270], "mẫu")
        == "Bạn đã học 270 phút. Hãy bắt đầu từ việc quá hạn."
    )
    assert Validator.keep_faithful_sentences("Bạn học 999 phút.", [270], "mẫu") == "mẫu"


def test_numbered_advice_is_kept_whole() -> None:
    text = "1. Xử lý 3 nhiệm vụ quá hạn. 2. Học 999 phút. 3. Làm bài kiểm tra."
    assert (
        Validator.keep_faithful_sentences(text, [3], "mẫu")
        == "1. Xử lý 3 nhiệm vụ quá hạn. 3. Làm bài kiểm tra."
    )


def test_losing_the_lead_sentence_restores_the_main_point() -> None:
    kept = Validator.keep_faithful_sentences(
        "Còn 999 việc quá hạn. Bạn thấy vướng ở đâu?", [3], "Hiện còn 3 nhiệm vụ quá hạn."
    )
    assert kept == "Hiện còn 3 nhiệm vụ quá hạn. Bạn thấy vướng ở đâu?"


def test_sentence_that_contradicts_the_trend_is_dropped() -> None:
    kept = Validator.keep_faithful_sentences(
        "Bạn học 95.0 phút. Bạn tiến bộ rõ.",
        [95],
        "mẫu",
        is_acceptable=lambda s: "tiến bộ" not in s,
    )
    assert kept == "Bạn học 95.0 phút."


@pytest.mark.parametrize(("completed", "target"), [(297, 300), (185, 185)])
def test_missed_minutes_target_is_not_raised(completed: int, target: int) -> None:
    summary = {"completed_minutes": completed, "planned_minutes": 540, "adherence_rate_pct": 90}
    followup = [{"metric_key": "completed_minutes", "status": "AUTO_MISSED", "target_value": 300.0}]
    items = propose_action_items(summary, build_insights(summary), followup)
    assert [i["target_value"] for i in items if i["id"] == "a_minutes"] == [target]


def test_low_adherence_month_holds_volume() -> None:
    summary = {
        "completed_minutes": 1134,
        "planned_minutes": 2160,
        "adherence_rate_pct": 52.9,
        "weekly_followup_rate_pct": 0.0,
    }
    items = propose_action_items(summary, build_insights(summary))
    assert next(i for i in items if i["id"] == "a_minutes")["target_value"] == 1134


def test_repeated_idle_period_gets_a_smaller_first_step() -> None:
    summary = {"completed_minutes": 0, "planned_minutes": 300}
    followup = [{"metric_key": "completed_sessions_count", "status": "AUTO_MISSED"}]
    insights = build_insights(summary)
    assert propose_action_items(summary, insights)[0]["target_value"] == 3
    assert propose_action_items(summary, insights, followup)[0]["target_value"] == 1


def test_suggestion_repeating_the_revision_commitment_is_dropped() -> None:
    commitment = {
        "id": "a_revision",
        "text": "Hoàn thành buổi ôn tập bù.",
        "metric_key": "revision_tasks_completed_count",
        "target_value": 1,
    }
    merged = merge_llm_action_items(
        [commitment], ["Làm buổi ôn tập bù cho cột mốc 1", "Viết lại sơ đồ vòng đời future"]
    )
    assert [i["id"] for i in merged] == ["a_revision", "a_llm_2"]


def test_weekly_metrics_keep_task_types_but_not_free_text() -> None:
    summary = {
        "completed_minutes": 90,
        "task_type_breakdown": {"THEORY": {"completed_minutes": 60, "note": "riêng tư"}},
        "mastery_level_counts": {"PROFICIENT": 4},
    }
    assert _weekly_metrics(summary) == {
        "completed_minutes": 90,
        "task_type_breakdown": {"THEORY": {"completed_minutes": 60}},
        "mastery_level_counts": {"PROFICIENT": 4},
    }


def test_concept_label_never_shows_internal_keys() -> None:
    assert _concept_label("milestone:abc", {"abc": "Ownership"}) == "Ownership"
    assert _concept_label("milestone:abc", {}) is None
    assert _concept_label("http-rest-fundamentals", {}) == "http rest fundamentals"


def test_missed_commitment_states_its_shortfall() -> None:
    previous = [{"id": "a_minutes", "metric_key": "completed_minutes", "target_value": 300}]
    missed = evaluate_action_followup(previous, {"completed_minutes": 297})[0]
    met = evaluate_action_followup(previous, {"completed_minutes": 310})[0]
    assert (missed["shortfall"], met["shortfall"]) == (3.0, None)
