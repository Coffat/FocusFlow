"""Unit tests for IncrementalMilestoneStreamParser (Workstream 2)."""

from __future__ import annotations

import json
import random

from src.planning.application.services.incremental_milestone_parser import (
    IncrementalMilestoneStreamParser,
)


def _sample_payload() -> dict[str, object]:
    return {
        "scope_summary": 'Phạm vi "Zero-to-Mastery" {v2} với "milestones": [{"fake": 1}] trong chuỗi',
        "deferred_scope": [],
        "milestones": [
            {
                "sequence_order": 1,
                "phase_order": 1,
                "phase_name": "Giai đoạn 1: Nền tảng & Cú pháp",
                "title": 'Biến, kiểu dữ liệu & chuỗi "thoát ký tự" \\ {nested}',
                "description": 'Học cú pháp cơ bản với ký tự đặc biệt: {} [] " \\n tiếng Việt.',
                "learning_outcomes": [
                    "Khai báo biến và hiểu kiểu dữ liệu",
                    'Xử lý chuỗi chứa dấu ngoặc "{ }" và dấu \\',
                ],
                "completion_criteria": "Hoàn thành 10 bài tập cơ bản",
                "estimated_effort_minutes": 480,
                "required_concepts": ["py-syntax"],
                "unverified_concepts": [],
                "dependencies": [],
            },
            {
                "sequence_order": 2,
                "phase_order": 1,
                "phase_name": "Giai đoạn 1: Nền tảng & Cú pháp",
                "title": "Hàm, Module & Cấu trúc dữ liệu",
                "description": "Tổ chức mã nguồn theo module và sử dụng dict/list/set.",
                "learning_outcomes": ["Viết hàm thuần", "Dùng dict & comprehension"],
                "completion_criteria": "Xây dựng CLI quản lý ghi chú",
                "estimated_effort_minutes": 600,
                "required_concepts": ["py-functions"],
                "unverified_concepts": ["py-modules"],
                "dependencies": [1],
            },
            {
                "sequence_order": 3,
                "phase_order": 2,
                "phase_name": "Giai đoạn 2: Xây dựng REST API",
                "title": "FastAPI Routing & Pydantic v2",
                "description": "Thiết kế endpoint chuẩn REST với validation chặt.",
                "learning_outcomes": ["Tạo router CRUD", "Validate schema bằng Pydantic"],
                "completion_criteria": "Triển khai API đạt 100% test",
                "estimated_effort_minutes": 720,
                "required_concepts": ["fastapi-routing"],
                "unverified_concepts": [],
                "dependencies": [1, 2],
            },
        ],
    }


def test_parser_emits_milestones_progressively_on_1_char_and_arbitrary_chunks() -> None:
    raw = json.dumps(_sample_payload(), ensure_ascii=False)

    # 1. Single-character streaming verifies incremental emission before end of payload
    parser = IncrementalMilestoneStreamParser()
    emitted: list[dict[str, object]] = []
    emitted_at_positions: list[int] = []
    for idx, ch in enumerate(raw):
        found = parser.feed(ch)
        if found:
            emitted.extend(found)
            emitted_at_positions.append(idx)

    assert len(emitted) == 3
    assert parser.emitted_count == 3
    assert parser.raw_text == raw
    assert [m["sequence_order"] for m in emitted] == [1, 2, 3]
    assert emitted[0]["phase_name"] == "Giai đoạn 1: Nền tảng & Cú pháp"
    assert emitted[0]["title"] == 'Biến, kiểu dữ liệu & chuỗi "thoát ký tự" \\ {nested}'
    assert emitted[2]["phase_order"] == 2
    # First milestone emitted strictly before the second, and both well before EOF
    assert (
        emitted_at_positions[0] < emitted_at_positions[1] < emitted_at_positions[2] < len(raw) - 1
    )

    # 2. Random chunk boundaries produce identical milestones
    rng = random.Random(42)
    parser2 = IncrementalMilestoneStreamParser()
    emitted2: list[dict[str, object]] = []
    pos = 0
    while pos < len(raw):
        step = rng.randint(1, 19)
        emitted2.extend(parser2.feed(raw[pos : pos + step]))
        pos += step

    assert emitted2 == emitted


def test_parser_handles_markdown_fences_and_nested_objects() -> None:
    payload = {
        "meta": {"milestones": [{"nested_should_ignore": True}]},
        "milestones": [
            {
                "sequence_order": 1,
                "phase_order": 1,
                "phase_name": "Phase 1",
                "title": "M1",
                "extra_nested": {"a": {"b": [1, 2, {"c": "}"}]}},
            },
            {
                "sequence_order": 2,
                "phase_order": 2,
                "phase_name": "Phase 2",
                "title": "M2",
            },
        ],
    }
    fenced = "```json\n" + json.dumps(payload, ensure_ascii=False, indent=2) + "\n```"

    parser = IncrementalMilestoneStreamParser()
    emitted: list[dict[str, object]] = []
    for i in range(0, len(fenced), 7):
        emitted.extend(parser.feed(fenced[i : i + 7]))

    assert len(emitted) == 2
    assert [m["title"] for m in emitted] == ["M1", "M2"]
    assert emitted[0]["extra_nested"] == {"a": {"b": [1, 2, {"c": "}"}]}}


def test_parser_supports_root_array_fallback_malformed_item_and_reset() -> None:
    # Root array fallback
    raw_arr = '[{"sequence_order": 1, "title": "Root 1"}, {"sequence_order": 2, "title": "Root 2"}]'
    parser = IncrementalMilestoneStreamParser()
    items = parser.feed(raw_arr)
    assert [i["title"] for i in items] == ["Root 1", "Root 2"]

    # Reset clears state for retry attempt
    parser.reset()
    assert parser.emitted_count == 0
    assert parser.raw_text == ""

    # Malformed object inside milestones array is skipped safely without crashing
    semi_broken = '{"milestones": [{bad json}, {"sequence_order": 1, "title": "Valid"}]}'
    recovered = parser.feed(semi_broken)
    assert len(recovered) == 1
    assert recovered[0]["title"] == "Valid"
    assert parser.emitted_count == 1
