# Báo cáo So sánh Hiệu năng LLM trên FocusFlow: `gemini-4-hydrogen` vs `qwen3:8b` vs `qwen3:4b`

**Ngày thực hiện:** 05/12/2026  
**Môi trường kiểm thử:** macOS (Apple Silicon), Ollama local (`http://127.0.0.1:11434/v1`), CobHub Gateway (`http://127.0.0.1:8045`), FocusFlow Backend (Docker `:8001`) + Frontend Angular (`:4200`).  
**Cấu hình giữ nguyên:** File `.env` gốc của dự án không bị sửa đổi; mọi lần chạy thử đều truyền biến môi trường trực tiếp (`AI_CONFIG_SOURCE=env`).

---

## 1. Tóm tắt kết quả (Executive Summary)

![Biểu đồ so sánh hiệu năng 3 model LLM](assets/llm_comparison/comparison_chart.png)

| Hạng mục kiểm thử | `gemini-4-hydrogen` (Baseline CobHub) | `qwen3:8b` (Ollama Local, 5.2 GB) | `qwen3:4b` (Ollama Local, 2.5 GB) |
| :--- | :--- | :--- | :--- |
| **Prove Grading** (`golden_prove_grading_v1.jsonl`, 24 kịch bản, timeout 25s) | **PASS 100%** (`false_pass_rate=0.0`, `correct_pass_rate=1.0`, `0` lỗi) | **FAIL** (`PROVE_GRADER_TIMEOUT` > 25s ngay kịch bản đầu) | **FAIL** (`PROVE_GRADER_TIMEOUT` > 25s ngay kịch bản đầu) |
| **Monthly Review** (`golden_monthly_review_v1.jsonl`, 11 kịch bản, timeout 10.5s) | **PASS 100%** (9/9 LLM call thành công, ~6.3s/call) | **FALLBACK 100%** (9/9 LLM call timeout > 10.5s, deterministic fallback cứu) | **FALLBACK 100%** (9/9 LLM call timeout > 10.5s, deterministic fallback cứu) |
| **Hard Planning E2E** (`hard_planning_6_goals.jsonl`, 6 mục tiêu) | **50.0% `pass@1`** (3/6), `judge=33.3%` (2/6), `e2e p50=66.2s` | **0.0% `pass@1`** (0/6), `clarifier p50=15.0s` (100% timeout) | **0.0% `pass@1`** (0/6), `clarifier p50=15.0s` (100% timeout) |
| **Web UI E2E** (`http://localhost:4200`: Clarify → Milestones → Tasks → Schedule) | **PASS 4/4 bước** (6.38s + 15.39s + 11.88s) | **FAIL ở Bước 1 (Clarify)** — Hiện banner lỗi kết nối AI | **FAIL ở Bước 1 (Clarify)** — Hiện banner lỗi kết nối AI |
| **Diagnostic không giới hạn Timeout** (Clarify 3 câu hỏi, timeout 180s) | **OK** trong **4.15s** (343 output tokens) | **FAIL** (`SchemaMismatchError` sau **14.53s**) | **OK** trong **42.50s** (1,818 output tokens — chậm gấp 10.2x) |

### Kết luận chính
1. **`qwen3:4b` và `qwen3:8b` chạy local qua Ollama hiện KHÔNG đáp ứng được SLA thời gian thực và yêu cầu Structured Output của FocusFlow** với cấu hình mặc định của hệ thống (`10.5s` Monthly Review, `15s` Clarifier, `25s` Prove Grading).
2. **Nguyên nhân gốc rễ kép:**
   - **Chi phí suy luận (Thinking Overhead):** Dòng `qwen3` mặc định bật chế độ suy luận nội bộ trước khi xuất JSON, làm số token sinh ra tăng vọt (ví dụ `qwen3:4b` tốn **1,818 output tokens** so với **343 tokens** của `gemini-4-hydrogen-low` cho cùng 1 prompt đơn giản), đẩy độ trễ lên **42.5s** (vượt ngưỡng timeout 15s–25s).
   - **Độ ổn định Schema JSON:** Với `qwen3:8b`, ngay cả khi không bị cắt bởi timeout ở bài test Diagnostic (14.53s), model vẫn trả về JSON thiếu trường bắt buộc (`AI_SCHEMA_VALIDATION_ERROR: questions: Field required [missing]`), do Ollama OpenAI-compatible endpoint không thực thi strict JSON Schema như `google-genai` SDK.
3. **Điểm sáng kiến trúc FocusFlow:** Cơ chế **Deterministic Fallback** của `MonthlyReview` (`periodic_review_llm_fallback`) hoạt động đúng thiết kế — khi `qwen3:4b` và `qwen3:8b` timeout cả 9/9 lần gọi LLM, hệ thống vẫn trả về báo cáo hợp lệ đạt 100% faithfulness và 0 jargon.

---

## 2. Chi tiết kết quả từng bộ kiểm thử Backend

### 2.1. Prove Mode Grading (`tests.ai_evals.prove_grading_eval --live`)
- **Mục tiêu:** Đánh giá khả năng chấm điểm bài làm người học trên 24 kịch bản (`CORRECT`, `FAKE`, `OFF_TOPIC`, `PARTIAL_SKIP`, `SUPERFICIAL`).
- **`gemini-4-hydrogen`:** Hoàn thành 24/24 kịch bản; `false_pass_rate = 0.0`, `correct_pass_rate = 1.0`, `misclassified = []`. Điểm trung bình `CORRECT = 99.4`, `FAKE = 0.0`, `OFF_TOPIC = 0.0`.
- **`qwen3:8b` & `qwen3:4b`:** Đều ném `ProveGradingUnavailableError` (`PROVE_GRADER_TIMEOUT`) ngay tại kịch bản đầu tiên do vượt ngưỡng `25.0s`.

### 2.2. Monthly SRL Review (`tests.ai_evals.monthly_review_eval --live`)
- **Mục tiêu:** Sinh nhận xét & hành động cải thiện cho 11 kịch bản chu kỳ tháng (9 kịch bản gọi LLM + 2 kịch bản biên).
- **`gemini-4-hydrogen`:** Cả 9/9 lần gọi `gemini-4-hydrogen-low` thành công (`~5.9s – 6.9s` mỗi lần, 0 repair attempts), đạt `1.0` trên cả 4 chỉ số (`faithfulness_rate`, `direction_accuracy`, `jargon_free_rate`, `action_item_grounding_rate`).
- **`qwen3:8b` & `qwen3:4b`:** Cả 9/9 lần gọi LLM đều log `periodic_review_llm_fallback` (`WEEKLY_REVIEW_TIMEOUT`, ngưỡng `10.5s`). Nhờ tầng fallback tất định của FocusFlow, kết quả đầu ra vẫn đạt `1.0` trên 4 chỉ số nhưng **không có nội dung AI thực tế**.

### 2.3. Hard Planning E2E (`tests.ai_evals.eval_runner --live --e2e`)
- **Dataset:** `hard_planning_6_goals.jsonl` (6 mục tiêu phức tạp, `trials_per_goal = 1`).
- **`gemini-4-hydrogen`:**
  - `pass_at_1 = 0.5 (3/6)`, `pass_with_judge_verdict = 0.3333 (2/6)`
  - Độ trễ p50 từng chặng: `clarifier = 8.82s`, `milestone_planner = 20.18s`, `decomposer = 35.31s`, `critics_judge_parallel = 4.47s`, `weekly = 5.47s`, `e2e_total = 66.18s`.
- **`qwen3:8b` & `qwen3:4b`:**
  - `pass_at_1 = 0.0 (0/6)`, `cases_with_proposal = 0`.
  - Chặng `clarifier` timeout 100% (6/6 đạt `p50 = 15.00s`), không thể đi tiếp sang `milestone_planner` hay `decomposer`.

---

## 3. Ảnh minh chứng kiểm thử Web UI thực tế (`http://localhost:4200`)

Kịch bản test giống hệt nhau trên cả 3 model: Đăng ký tài khoản mới qua OTP → Cấu hình Availability (`Busy Pro`) → Tạo mục tiêu *"Học Python FastAPI & Clean Architecture trong 4 tuần"* (`INTERMEDIATE`) → Chạy 4 bước AI Roadmap.

### 3.1. Baseline: `gemini-4-hydrogen` (PASS 4/4 bước)

1. **Bước 1 — AI Diagnostic Clarification (`6,378 ms`):** Sinh bộ câu hỏi trắc nghiệm làm rõ mục tiêu bằng tiếng Việt rõ ràng.
   ![Gemini Bước 1 Clarify](assets/llm_comparison/gemini_4_hydrogen/01_clarification_questions.png)

2. **Bước 2 — Sinh Cột mốc học tập SSE (`15,389 ms`):** Chia lộ trình thành 6 milestone tuần tự hợp lý.
   ![Gemini Bước 2 Milestones](assets/llm_comparison/gemini_4_hydrogen/02_milestones_generated.png)

3. **Bước 3 — Phân rã Nhiệm vụ & Nguồn học (`11,875 ms`):** Sinh đầy đủ nhiệm vụ Lý thuyết / Thực hành / Ôn tập kèm tài liệu tham khảo và tiêu chí hoàn thành.
   ![Gemini Bước 3 Tasks](assets/llm_comparison/gemini_4_hydrogen/03_tasks_and_resources.png)

4. **Bước 4 — Xếp Thời khóa biểu (`SpatioTemporal Timetable`):** Sắp xếp các block học vào lịch rảnh thực tế của người học.
   ![Gemini Bước 4 Schedule](assets/llm_comparison/gemini_4_hydrogen/04_schedule_timetable.png)

### 3.2. `qwen3:8b` (FAIL tại Bước 1)

Khi gọi API Clarify, `qwen3:8b` vượt quá timeout của backend; giao diện hiển thị banner đỏ *"Hệ thống AI hiện đang bận hoặc gặp sự cố kết nối. Vui lòng bấm 'Thử lại' sau giây lát."* và rơi về JSON bối cảnh `PARTIAL` mặc định:

![Qwen3 8B Error State](assets/llm_comparison/qwen3_8b/error_state.png)

### 3.3. `qwen3:4b` (FAIL tại Bước 1)

Tương tự `qwen3:8b`, `qwen3:4b` timeout ở Bước 1 Clarify trên giao diện Web UI:

![Qwen3 4B Error State](assets/llm_comparison/qwen3_4b/error_state.png)

---

## 4. Khuyến nghị kỹ thuật nếu muốn dùng Qwen Local trong tương lai

1. **Tắt chế độ thinking mặc định khi gọi qua Ollama** (hoặc dùng bản instruct không thinking như `qwen2.5:7b-instruct` / truyền `reasoning_effort="none"` hoặc `/no_think` trong system prompt cho Qwen3) để giảm độ trễ từ ~42s xuống mức ~3–8s.
2. **Dùng Ollama Structured Outputs (`format: <json_schema>`)** thay vì OpenAI-compatible endpoint mặc định nếu muốn tránh lỗi `SchemaMismatchError` như đã gặp ở `qwen3:8b`.
3. **Giữ nguyên `gemini-4-hydrogen` cho Production/Staging:** Hiện tại chỉ `gemini-4-hydrogen` đáp ứng đồng thời cả độ trễ (<15s cho Clarify/Monthly Review) lẫn độ chính xác schema phức tạp của Decomposer & Prove Grader.
