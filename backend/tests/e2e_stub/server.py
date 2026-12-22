"""Standalone Gemini v1beta HTTP stub server for E2E CI without mock code in backend/src/."""

from __future__ import annotations

import html
import json
import os
import re
from collections.abc import AsyncIterator
from datetime import date, timedelta
from typing import Any
from uuid import NAMESPACE_DNS, uuid5

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse

DEFAULT_PORT = int(os.getenv("E2E_LLM_STUB_PORT", "8090"))

_UUID_RE = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
_MILESTONE_ID_JSON_RE = re.compile(
    r'"milestone_id"\s*:\s*"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})"'
)
_DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
_SLOT_RE = re.compile(
    r"(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\s*:\s*(\d{2}:\d{2})-(\d{2}:\d{2})",
    re.IGNORECASE,
)
_WEEKDAY_NAMES = (
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
    "friday",
    "saturday",
    "sunday",
)
_CANONICAL_DIMENSIONS = (
    "TARGET_OUTCOME",
    "PRIOR_KNOWLEDGE",
    "PRACTICAL_EXPERIENCE",
    "TIME_COMMITMENT",
    "TIMELINE",
    "DESIRED_DEPTH",
    "LEARNING_PREFERENCE",
)
_PROVE_STOPWORDS = frozenset(
    "và là của các có cho với một những được trong khi này đó thì để như từ theo không bạn "
    "the a an of to is are in on for and or with this that it be by as at".split()
)
_PROVE_ROLE_BUDGET = {"CONCEPTUAL": 40, "EXAMPLE": 30, "APPLICATION": 30}

app = FastAPI(title="FocusFlow E2E Gemini LLM Stub", version="1.0.0")


def _extract_prompt_text(body: dict[str, Any]) -> tuple[str, str]:
    sys_inst = body.get("systemInstruction") or body.get("system_instruction") or {}
    sys_parts = sys_inst.get("parts") or [] if isinstance(sys_inst, dict) else []
    system_prompt = "\n".join(
        str(p.get("text", "")) for p in sys_parts if isinstance(p, dict) and p.get("text")
    )

    contents = body.get("contents") or []
    user_chunks: list[str] = []
    if isinstance(contents, list):
        for item in contents:
            if isinstance(item, dict):
                for part in item.get("parts") or []:
                    if isinstance(part, dict) and part.get("text"):
                        user_chunks.append(str(part["text"]))
    return system_prompt, "\n".join(user_chunks)


def _prove_tokens(text: str) -> set[str]:
    words = re.findall(r"[\wÀ-ỹ]+", html.unescape(text or "").lower())
    return {w for w in words if len(w) >= 2 and w not in _PROVE_STOPWORDS}


def _prove_questions_payload(effective_prompt: str) -> dict[str, Any]:
    concepts: list[str] = []
    outcomes: list[str] = []
    milestone_text = ""
    match = re.search(
        r"<milestone_data[^>]*>(.*?)</milestone_data>", effective_prompt, flags=re.DOTALL
    )
    if match:
        milestone_text = html.unescape(match.group(1))
        try:
            data = json.loads(milestone_text)
            concepts = [str(c) for c in data.get("concepts", []) if str(c).strip()][:3]
            outcomes = [str(o) for o in data.get("learning_outcomes", []) if str(o).strip()]
        except (ValueError, AttributeError):
            pass
    focus = "; ".join(outcomes[:3]) or "nguyên lý cốt lõi của cột mốc"
    ground = _prove_tokens(milestone_text)
    alignment = []
    for ref, body in re.findall(
        r'<learner_takeaway[^>]*ref="(t\d+)"[^>]*>(.*?)</learner_takeaway>',
        effective_prompt,
        flags=re.DOTALL,
    ):
        overlap = len(_prove_tokens(body) & ground)
        flag = "ALIGNED" if overlap >= 3 else ("SUPERFICIAL" if overlap >= 1 else "OFF_TOPIC")
        alignment.append({"ref": ref, "flag": flag})
    return {
        "questions": [
            {
                "id": "q1",
                "role": "CONCEPTUAL",
                "prompt": "Giải thích nguyên lý cốt lõi của cột mốc bằng lời của bạn.",
                "concept_keys": concepts,
                "assessment_focus": focus,
            },
            {
                "id": "q2",
                "role": "EXAMPLE",
                "prompt": "Nêu một lỗi thường gặp khi triển khai và cách phát hiện, khắc phục.",
                "concept_keys": concepts,
                "assessment_focus": focus,
            },
            {
                "id": "q3",
                "role": "APPLICATION",
                "prompt": "Vận dụng kiến thức vừa học vào một tình huống bài toán mới.",
                "concept_keys": concepts,
                "assessment_focus": focus,
            },
        ],
        "takeaway_alignment": alignment,
    }


def _prove_grade_payload(effective_prompt: str) -> dict[str, Any]:
    pattern = re.compile(
        r"question_id=(?P<qid>\w+) role=(?P<role>\w+).*?"
        r"<assessment_focus>(?P<focus>.*?)</assessment_focus>.*?"
        r"<learner_answer[^>]*>(?P<answer>.*?)</learner_answer>",
        flags=re.DOTALL | re.IGNORECASE,
    )
    grades: list[dict[str, Any]] = []
    for match in pattern.finditer(effective_prompt):
        role = match.group("role").upper()
        budget = _PROVE_ROLE_BUDGET.get(role, 30)
        focus = _prove_tokens(match.group("focus"))
        answer_text = match.group("answer")
        answer = _prove_tokens(answer_text)
        overlap = len(answer & focus) / max(1, len(focus)) if focus else 0.0
        length_factor = min(1.0, len(answer_text.split()) / 12)
        ratio = (min(1.0, 0.3 + overlap * 1.4) if overlap > 0 else 0.1) * length_factor
        addressed = overlap >= 0.25 and len(answer_text.split()) >= 8
        mistake = (
            "NONE"
            if ratio >= 0.7
            else ("CONCEPT_MISCONCEPTION" if overlap < 0.15 else "LACK_OF_PRACTICE")
        )
        grades.append(
            {
                "question_id": match.group("qid"),
                "points": round(budget * ratio),
                "is_addressed": addressed,
                "mistake_category": mistake,
                "evidence": (
                    "Câu trả lời bám sát ý cốt lõi của câu hỏi."
                    if addressed
                    else "Câu trả lời chưa nêu được ý cốt lõi mà câu hỏi yêu cầu."
                ),
            }
        )
    if not grades:
        grades = [
            {
                "question_id": "q1",
                "points": 32,
                "is_addressed": True,
                "mistake_category": "NONE",
                "evidence": "Câu trả lời bám sát ý cốt lõi của câu hỏi.",
            }
        ]
    weak = any(g["mistake_category"] != "NONE" for g in grades)
    return {
        "question_grades": grades,
        "corrective_action": (
            "Ôn lại các ý cốt lõi còn thiếu, tự viết lại ví dụ và thử vận dụng vào tình huống mới."
            if weak
            else None
        ),
    }


def _parse_approved_milestones(text: str) -> list[dict[str, Any]]:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("approved_milestones:"):
            raw_json = stripped.split(":", 1)[1].strip()
            try:
                parsed = json.loads(raw_json)
                if isinstance(parsed, list):
                    return [item for item in parsed if isinstance(item, dict)]
            except json.JSONDecodeError:
                pass
    return []


def _build_tasks_payload(text: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    approved_milestones = _parse_approved_milestones(text)
    seq_by_mid: dict[str, int] = {}
    json_concepts: list[str] = []
    for item in approved_milestones:
        mid_val = str(item.get("milestone_id") or "").strip()
        if mid_val and isinstance(item.get("sequence_order"), int):
            seq_by_mid[mid_val] = int(item["sequence_order"])
        for rc in item.get("required_concepts") or ():
            if str(rc).strip():
                json_concepts.append(str(rc).strip())

    explicit_mids = list(dict.fromkeys(_MILESTONE_ID_JSON_RE.findall(text)))
    if not explicit_mids and "MILESTONE_IDS:" in text:
        explicit_mids = list(dict.fromkeys(_UUID_RE.findall(text.split("MILESTONE_IDS:", 1)[1])))
    found_uuids = explicit_mids or list(dict.fromkeys(_UUID_RE.findall(text)))
    milestone_ids = (
        found_uuids[:5]
        if found_uuids
        else [str(uuid5(NAMESPACE_DNS, f"ms-{i}")) for i in range(1, 4)]
    )

    found_dates = _DATE_RE.findall(text)
    base_date = date(2026, 12, 14)
    if found_dates:
        try:
            base_date = date.fromisoformat(found_dates[0])
        except ValueError:
            pass

    slots_by_day: dict[str, tuple[str, str]] = {}
    for d_name, s_time, e_time in _SLOT_RE.findall(text):
        d_key = d_name.lower()
        if d_key not in slots_by_day:
            slots_by_day[d_key] = (s_time, e_time)

    concept_pool = list(dict.fromkeys(json_concepts)) or [
        "py-syntax-variables",
        "fastapi-routing-pydantic",
    ]
    task_types = ("THEORY", "PRACTICE", "REVIEW")
    tasks: list[dict[str, Any]] = []
    dependencies: list[dict[str, Any]] = []
    day_offset = 0

    for idx, mid in enumerate(milestone_ids):
        m_seq = seq_by_mid.get(mid, idx + 1)
        chosen_date = base_date + timedelta(days=day_offset)
        if slots_by_day:
            for step in range(14):
                candidate = base_date + timedelta(days=day_offset + step)
                if _WEEKDAY_NAMES[candidate.weekday()] in slots_by_day:
                    chosen_date = candidate
                    day_offset += step
                    break
        wname = _WEEKDAY_NAMES[chosen_date.weekday()]
        start_hhmm = (
            slots_by_day[wname][0]
            if wname in slots_by_day
            else ("14:00" if wname in ("saturday", "sunday") else "19:30")
        )
        sh, sm = (int(x) for x in start_hhmm.split(":"))
        duration_mins = 60
        total_end_m = sh * 60 + sm + duration_mins
        end_date = chosen_date + timedelta(days=total_end_m // 1440)
        eh, em = (total_end_m % 1440) // 60, total_end_m % 60
        task_id = f"T{idx + 1}"
        tasks.append(
            {
                "task_id": task_id,
                "milestone_id": mid,
                "title": f"Phiên tự học chuyên sâu #{m_seq}",
                "description": f"Thực hành và ghi chú chủ động cho cột mốc #{m_seq}.",
                "task_type": task_types[(m_seq - 1) % len(task_types)],
                "learning_objective": f"Nắm vững kiến thức cốt lõi và vận dụng được nội dung cột mốc #{m_seq}",
                "completion_criteria": f"Hoàn thành bài tập kiểm tra cột mốc #{m_seq} và ghi chú tổng kết",
                "concept_ids": concept_pool,
                "covered_outcome_ids": [f"M{m_seq}-O{o}" for o in range(1, 9)],
                "resource_ids": [],
                "estimated_minutes": duration_mins,
                "scheduled_date": chosen_date.isoformat(),
                "scheduled_start": f"{chosen_date.isoformat()}T{sh:02d}:{sm:02d}:00+00:00",
                "scheduled_end": f"{end_date.isoformat()}T{eh:02d}:{em:02d}:00+00:00",
            }
        )
        if idx > 0:
            dependencies.append(
                {
                    "predecessor_id": tasks[idx - 1]["task_id"],
                    "successor_id": task_id,
                    "is_mandatory": True,
                }
            )
        day_offset += 1

    return tasks, dependencies


def _build_clarification_questions(schema: dict[str, Any]) -> dict[str, Any]:
    q_max = ((schema.get("properties") or {}).get("questions") or {}).get("maxItems")
    questions = [
        {
            "id": "q1",
            "question": "Bạn đã từng làm việc với những ngôn ngữ hoặc công cụ liên quan nào trước đây?",
            "text": "Bạn đã từng làm việc với những ngôn ngữ hoặc công cụ liên quan nào trước đây?",
            "placeholder": "Chọn mức độ tiếp xúc trước đây của bạn...",
            "question_type": "single_choice",
            "type": "single_choice",
            "options": [
                "Chưa từng tiếp xúc, bắt đầu từ số 0",
                "Đã tự học cú pháp và khái niệm cơ bản",
                "Đã làm bài tập nhỏ hoặc mini project",
                "Đã đi làm và có kinh nghiệm thực tế",
            ],
            "question_purpose": "Xác định điểm xuất phát thực tế để tránh lặp lại kiến thức đã vững.",
            "purpose": "Xác định điểm xuất phát thực tế để tránh lặp lại kiến thức đã vững.",
            "expected_answer_format": "Chọn 1 đáp án phù hợp nhất.",
            "diagnostic_dimension": "PRIOR_KNOWLEDGE",
        },
        {
            "id": "q2",
            "question": "Sản phẩm đầu ra hoặc kết quả cụ thể bạn muốn đạt được sau lộ trình này là gì?",
            "text": "Sản phẩm đầu ra hoặc kết quả cụ thể bạn muốn đạt được sau lộ trình này là gì?",
            "placeholder": "VD: Tự xây dựng được REST API hoàn chỉnh...",
            "question_type": "text",
            "type": "text",
            "options": [],
            "question_purpose": "Định hướng bài tập thực hành và tiêu chí hoàn thành cột mốc.",
            "purpose": "Định hướng bài tập thực hành và tiêu chí hoàn thành cột mốc.",
            "expected_answer_format": "Nêu mục tiêu đầu ra cụ thể.",
            "diagnostic_dimension": "TARGET_OUTCOME",
        },
        {
            "id": "q3",
            "question": "Bạn ưu tiên phong cách học qua dự án thực hành ngay hay nắm chắc lý thuyết nền tảng trước?",
            "text": "Bạn ưu tiên phong cách học qua dự án thực hành ngay hay nắm chắc lý thuyết nền tảng trước?",
            "placeholder": "Chọn phong cách học tập ưa thích...",
            "question_type": "single_choice",
            "type": "single_choice",
            "options": [
                "70% thực hành làm dự án nhỏ, 30% lý thuyết nền tảng",
                "Cân bằng 50% lý thuyết cốt lõi - 50% thực hành",
                "Nắm chắc lý thuyết chuyên sâu trước khi làm bài tập",
            ],
            "question_purpose": "Cân bằng tỷ lệ bài học lý thuyết, thực hành và ôn tập.",
            "purpose": "Cân bằng tỷ lệ bài học lý thuyết, thực hành và ôn tập.",
            "expected_answer_format": "Chọn 1 đáp án phù hợp nhất.",
            "diagnostic_dimension": "LEARNING_PREFERENCE",
        },
    ]
    if q_max == 1:
        return {"questions": [questions[0]]}
    return {
        "questions": questions,
        "initial_assumptions": [],
        "missing_dimensions": ["PRIOR_KNOWLEDGE", "TARGET_OUTCOME", "LEARNING_PREFERENCE"],
    }


def _build_structured_payload(
    system_prompt: str, user_prompt: str, schema: dict[str, Any]
) -> dict[str, Any]:
    effective_prompt = f"{system_prompt}\n{user_prompt}"
    props = schema.get("properties", {}) if isinstance(schema, dict) else {}

    if "[INDEPENDENT_CRITIC:" in effective_prompt:
        return {"status": "PASS", "score": 100, "issues": []}

    if set(props.keys()) == {"status"} or user_prompt.strip() == "Connection test.":
        return {"status": "OK"}

    if "question_grades" in props:
        return _prove_grade_payload(effective_prompt)

    if "strengths_feedback" in props and "bottlenecks_feedback" in props:
        return {
            "strengths_feedback": "Hoàn thành tốt các phiên học tập theo đúng dữ liệu thống kê tuần.",
            "bottlenecks_feedback": "Cần duy trì nhịp độ ổn định và rà soát các khối học còn tồn đọng.",
            "action_recommendations": "Ưu tiên thực hiện kiểm chứng kiến thức cho cột mốc trọng tâm tiếp theo.",
            "action_items": ["Hoàn thành phiên thực hành tiếp theo đúng khung giờ đã chọn."],
        }

    if "questions" in props:
        q_items = (props.get("questions") or {}).get("items") or {}
        q_item_props = q_items.get("properties") or {}
        if "assessment_focus" in q_item_props or "takeaway_alignment" in props:
            return _prove_questions_payload(effective_prompt)
        return _build_clarification_questions(schema)

    if "daily_load_percent" in props:
        return {
            "daily_load_percent": 80,
            "session_minutes": 45,
            "strategy_title": "Học bù nhẹ nhàng",
            "placement_rationale": (
                "Bạn vừa lỡ một vài buổi nên phần học bù được chia nhỏ. "
                "Nhịp học nhẹ hơn giúp bạn quay lại đều đặn mà vẫn kịp mục tiêu."
            ),
        }

    if "tasks" in props:
        tasks, deps = _build_tasks_payload(effective_prompt)
        return {"tasks": tasks, "dependencies": deps}

    if "milestones" in props:
        return {
            "scope_summary": "Bao phủ đầy đủ các cột mốc trọng tâm phù hợp với quỹ thời gian và trình độ hiện tại.",
            "deferred_scope": [],
            "milestones": [
                {
                    "sequence_order": 1,
                    "phase_order": 1,
                    "phase_name": "Giai đoạn 1: Nền tảng & Thiết lập",
                    "title": "Nền tảng cốt lõi & Thiết lập môi trường",
                    "description": "Nắm vững kiến thức nền tảng và chuẩn bị công cụ thực hành.",
                    "learning_outcomes": [
                        "Hiểu rõ các khái niệm cơ sở và cấu trúc dữ liệu nền tảng",
                        "Thiết lập hoàn chỉnh môi trường phát triển và kiểm thử cục bộ",
                    ],
                    "completion_criteria": "Hoàn thành bài tập khởi động và vượt qua bộ test cơ bản",
                    "estimated_effort_minutes": 180,
                    "required_concepts": ["py-syntax-variables"],
                    "unverified_concepts": [],
                    "dependencies": [],
                },
                {
                    "sequence_order": 2,
                    "phase_order": 2,
                    "phase_name": "Giai đoạn 2: Thực hành & Kiến trúc",
                    "title": "Thực hành chuyên sâu & Xây dựng cấu trúc",
                    "description": "Áp dụng lý thuyết vào các bài tập thực tiễn có kiểm soát.",
                    "learning_outcomes": [
                        "Triển khai các thành phần cốt lõi theo kiến trúc phân tầng",
                        "Xử lý kiểm tra đầu vào và các trường hợp biên",
                    ],
                    "completion_criteria": "Xây dựng module chức năng hoạt động ổn định với độ phủ test >= 80%",
                    "estimated_effort_minutes": 240,
                    "required_concepts": ["py-control-flow-functions"],
                    "unverified_concepts": [],
                    "dependencies": [1],
                },
                {
                    "sequence_order": 3,
                    "phase_order": 3,
                    "phase_name": "Giai đoạn 3: Tổng hợp & Kiểm thử",
                    "title": "Tổng hợp, Kiểm thử & Đánh giá toàn diện",
                    "description": "Hoàn thiện dự án thực tế và tự đánh giá theo chuẩn SRL.",
                    "learning_outcomes": [
                        "Tích hợp toàn bộ luồng nghiệp vụ và tối ưu hiệu năng",
                        "Tự đánh giá tiến độ và đúc kết bài học sau cột mốc",
                    ],
                    "completion_criteria": "Hoàn thành dự án tổng hợp và vượt qua toàn bộ cổng kiểm duyệt",
                    "estimated_effort_minutes": 240,
                    "required_concepts": ["fastapi-routing-pydantic"],
                    "unverified_concepts": [],
                    "dependencies": [2],
                },
            ],
        }

    if "score" in props and ("issues" in props or "advisory_warnings" in props):
        return {
            "overall_status": "PASS",
            "pedagogical_score": 92.0,
            "score": 92,
            "issues": [],
            "warnings": [],
            "advisory_warnings": [],
        }

    if "score" in props and "corrective_action" in props:
        return {"score": 85, "status": "PASSED", "corrective_action": None}

    return {
        "status": "stub_generated",
        "summary": "E2E deterministic LLM stub response.",
    }


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1beta/models/{model_path:path}")
async def gemini_generate(model_path: str, request: Request) -> Any:
    model_name, _, action = model_path.partition(":")
    body = await request.json()
    system_prompt, user_prompt = _extract_prompt_text(body if isinstance(body, dict) else {})
    gen_cfg = (
        (body.get("generationConfig") or body.get("generation_config") or {})
        if isinstance(body, dict)
        else {}
    )
    schema = gen_cfg.get("responseJsonSchema") or gen_cfg.get("responseSchema") or {}
    response_mime = str(gen_cfg.get("responseMimeType") or "")
    has_tools = bool(body.get("tools")) if isinstance(body, dict) else False

    if has_tools and response_mime != "application/json":
        text_output = "Proceeding directly to structured JSON output."
    else:
        payload = _build_structured_payload(
            system_prompt, user_prompt, schema if isinstance(schema, dict) else {}
        )
        text_output = json.dumps(payload, ensure_ascii=False)

    usage = {
        "promptTokenCount": 128,
        "candidatesTokenCount": 256,
        "totalTokenCount": 384,
    }

    is_stream = action == "streamGenerateContent" or request.query_params.get("alt") == "sse"
    if not is_stream:
        return JSONResponse(
            {
                "candidates": [
                    {
                        "content": {"role": "model", "parts": [{"text": text_output}]},
                        "finishReason": "STOP",
                        "index": 0,
                    }
                ],
                "usageMetadata": usage,
                "modelVersion": model_name or "gemini-e2e-stub",
            }
        )

    async def _sse_chunks() -> AsyncIterator[bytes]:
        chunk_size = 64
        parts = [
            text_output[i : i + chunk_size] for i in range(0, len(text_output), chunk_size)
        ] or [""]
        for idx, piece in enumerate(parts):
            is_last = idx == len(parts) - 1
            chunk_obj: dict[str, Any] = {
                "candidates": [
                    {
                        "content": {"role": "model", "parts": [{"text": piece}]},
                        "index": 0,
                        **({"finishReason": "STOP"} if is_last else {}),
                    }
                ],
                "modelVersion": model_name or "gemini-e2e-stub",
            }
            if is_last:
                chunk_obj["usageMetadata"] = usage
            yield f"data: {json.dumps(chunk_obj, ensure_ascii=False)}\n\n".encode()

    return StreamingResponse(_sse_chunks(), media_type="text/event-stream")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=DEFAULT_PORT)
