"""EXP-19 (24/12/2026): duplicate LLM commitments and valid coaching text thrown away."""

from src.evaluation.domain.services.review_insights import merge_llm_action_items

_DETERMINISTIC = [
    {
        "id": "a_overdue",
        "text": "Xử lý hết 1 nhiệm vụ đang quá hạn.",
        "metric_key": "overdue_tasks_count",
        "target_value": 0,
    },
    {
        "id": "a_minutes",
        "text": "Học tối thiểu 515 phút trong kỳ tới.",
        "metric_key": "completed_minutes",
        "target_value": 515,
    },
]


def test_llm_items_restating_a_measured_commitment_are_dropped() -> None:
    merged = merge_llm_action_items(
        _DETERMINISTIC,
        [
            "Xử lý dứt điểm 1 nhiệm vụ đang quá hạn (bài gRPC) để đưa số nhiệm vụ quá hạn về 0.",
            "Duy trì nhịp độ học tập để đạt tối thiểu 515 phút trong tuần tới.",
            "Viết lại ví dụ gRPC streaming trước khi làm bài tiếp theo.",
        ],
    )

    assert [i["id"] for i in merged] == ["a_overdue", "a_minutes", "a_llm_3"]


def test_time_boxed_tactics_are_not_treated_as_duplicates() -> None:
    merged = merge_llm_action_items(
        _DETERMINISTIC, ["Dành 25 phút đầu mỗi buổi để ôn lại ghi chú."]
    )

    assert len(merged) == 3
