# FocusFlow — Báo cáo Kiểm thử LLM Thật & Xác minh E2E (Prove Mode v2, Revision Insert, Mastery, Weekly v3 / Monthly & Domino Overrun)

- **Ngày thực hiện:** 2026-12-03 (`19:45–20:05 +07:00`)
- **Commit / Branch:** `8dc1f3d` (`main`, PR #28, Alembic head `0020_review_cycles_revision`)
- **Môi trường kiểm chứng:** Docker Compose stack (`focusflow-postgres` PostgreSQL 16 + pgvector, `focusflow-redis` Redis 7, `focusflow-mailpit`, `focusflow-backend` FastAPI + Taskiq worker/scheduler `:8000`, `focusflow-frontend` Angular 21 `:3000`)
- **Gateway & Model AI thật:** `cobhub` gateway (`http://127.0.0.1:8045`) với `gemini-4-hydrogen-low` (cho `prove_grading_eval --live`) và `gemini-4-hydrogen-{low,medium,high}` (cho stack Docker E2E live)
- **Tài khoản test cô lập:** `e2e.provev2.1796302640601@gmail.com` (Roadmap ID: `01a23bfb-2898-7c67-a55f-47c810e541b6`, không xóa hoặc thay đổi dữ liệu người dùng khác)
- **Thư mục ảnh minh chứng:** [`docs/evidence/prove_v2_live_screenshots/`](../evidence/prove_v2_live_screenshots/)
- **Kết luận tổng thể:** **PASS** cho bộ chấm Prove Mode v2 trên LLM thật (`24/24` scenario chính xác, `false_pass_rate = 0.0%`, `correct_pass_rate = 100.0%`) và **PASS** cho toàn bộ luồng E2E live từ trình duyệt qua LLM thật, DB thật và UI thật *(kèm các lưu ý về cấu hình model trên gateway và các quan sát phụ tại Mục 4)*.

---

## 1. Tóm tắt kết quả & Khám phá cấu hình Gateway

### 1.1. Tình trạng model trên `cobhub` (`http://127.0.0.1:8045`)

Trước khi chạy kiểm thử thật, quá trình dò `GET /v1/models` và gọi thử trực tiếp qua `google.genai` phát hiện:

| Model cấu hình mặc định / thử nghiệm | Phản hồi thực tế từ `cobhub` | Ghi chú |
|---|---|---|
| `gemini-3.8-flash-low` / `-medium` / `-high` | `404 NOT_FOUND` (`model_not_found`) | Không tồn tại trên endpoint upstream của gateway |
| `gemini-3.8-flash`, `gemini-3.8-flash-tiered` | `503 Service Unavailable` | `All accounts rate-limited. Cooldown wait 579241s` |
| `gemini-4-hydrogen-low`, `-medium`, `-high`, `gemini-4-carbon-low` | **`200 OK`** | Phản hồi ổn định; được dùng qua biến môi trường runtime (không sửa `.env`) |

### 1.2. Bảng tổng hợp kết quả kiểm thử LLM thật

| Hạng mục kiểm thử | Công cụ / Lệnh | Kết quả đo được | Trạng thái |
|---|---|---|---|
| **Golden Eval Prove Grading (`--live`)** | `.venv/bin/python -m tests.ai_evals.prove_grading_eval --live` | `24/24` scenarios: `correct_pass_rate = 1.0`, `false_pass_rate = 0.0`, `misclassified = []` | **PASS** |
| **Độ trễ & Token (`prove_grading_eval`)** | Telemetry `LiteLLMAdapter` (`gemini-4-hydrogen-low`, 24 calls) | `min = 3.33s`, `p50 = 5.07s`, `p95 = 10.03s`, `max = 10.61s`, `retries = 0`, `51,707` tokens | **PASS** |
| **Roadmap AI Flow (Clarify → Milestones → Decomposer → Apply)** | Playwright live trên `http://localhost:3000` | Sinh 5 cột mốc, 11 phiên học (`720` phút), Apply thành `OfficialSchedule` `ACTIVE` | **PASS** |
| **Prove Mode v2 — Chặn khi chưa xong Task** | UI Dialog + `POST .../proofs/generate-jobs` | Trả lỗi chặn rõ tên các nhiệm vụ còn lại của cột mốc | **PASS** |
| **Prove Mode v2 — Chấm Fail & Khóa 24h + Ôn bù** | UI Dialog + LLM thật (`Chặng #1`) | `NEEDS_REVIEW`, `10/100` (`q1: 10/40`, `q2: 0/30`, `q3: 0/30`), cooldown 24h, Apply `REVISION_INSERT` 20 phút | **PASS** |
| **Prove Mode v2 — Chấm Đạt (`PROVEN`)** | UI Dialog + LLM thật (`Chặng #2`) | `PASSED` (`ĐÃ KIỂM CHỨNG (PROVEN)`), `100/100` (`40/40`, `30/30`, `30/30`), cập nhật Mastery | **PASS** |
| **Tab Mastery & Đến hạn ôn tập** | `/analytics` tab `Năng lực học tập` | Hiển thị 8 khái niệm (`4 NOVICE`, `4 PROFICIENT`) + 4 khái niệm đến hạn ôn kèm nút `Lên lịch ôn` | **PASS** *(mô phỏng trôi 24h trên user test)* |
| **Weekly Review v3 & Monthly Review** | `/analytics` tab `Đánh giá tuần` + LLM thật | Weekly `202` (1 cam kết đo được + 2 gợi ý LLM bám sát phản tư), Monthly `202` (`1/2` Prove đạt, `4` PROFICIENT) | **PASS** |
| **Domino Shift Overrun Banner** | `/roadmaps` Pause vượt `target_date` | Hiện cảnh báo trễ hạn kèm 2 nút `Tối ưu lại lịch (bản nháp)` và `Tăng giờ rảnh` | **PASS** |

---

## 2. Kết quả Golden Evaluation Bộ chấm Prove Mode v2 (`--live`)

Chạy trực tiếp bộ 24 kịch bản trong [`golden_prove_grading_v1.jsonl`](../../backend/tests/ai_evals/datasets/golden_prove_grading_v1.jsonl) (4 chủ đề × 6 trường hợp: `8` `CORRECT`, `4` `SUPERFICIAL`, `4` `FAKE`, `4` `OFF_TOPIC`, `4` `PARTIAL_SKIP`) qua `SubmitMilestoneProofUseCase` và `LiteLLMAdapter`:

```bash
cd backend && \
LLM_BASE_URL=http://127.0.0.1:8045 \
LLM_MODEL=gemini-4-hydrogen-medium \
LLM_MODEL_LOW=gemini-4-hydrogen-low \
LLM_MODEL_MEDIUM=gemini-4-hydrogen-medium \
LLM_MODEL_HIGH=gemini-4-hydrogen-high \
LLM_FALLBACK_MODELS="" \
.venv/bin/python -m tests.ai_evals.prove_grading_eval --live
```

### Kết quả JSON thu được

```json
{
  "dataset": "golden_prove_grading_v1.jsonl",
  "scenarios": 24,
  "false_pass_rate": 0.0,
  "correct_pass_rate": 1.0,
  "pass_rate_by_label": {
    "CORRECT": 1.0,
    "FAKE": 0.0,
    "OFF_TOPIC": 0.0,
    "PARTIAL_SKIP": 0.0,
    "SUPERFICIAL": 0.0
  },
  "mean_score_by_label": {
    "CORRECT": 97.4,
    "SUPERFICIAL": 1.2,
    "FAKE": 0.0,
    "OFF_TOPIC": 0.0,
    "PARTIAL_SKIP": 66.8
  },
  "misclassified": []
}
```

### Thống kê Telemetry (`24` lời gọi LLM thật)

- **Model thực tế:** `gemini-4-hydrogen-low` (`retries = 0`, `repair_attempts = 0` trên toàn bộ 24/24 calls)
- **Độ trễ (`total_elapsed_ms`):** `min = 3,334.2 ms`, **`p50 = 5,065.6 ms`**, **`p95 = 10,027.7 ms`**, `max = 10,613.6 ms`
- **Token tiêu thụ:** `32,529` prompt tokens + `19,178` output tokens (trong đó `11,647` thinking tokens), tổng `51,707` tokens.
- **Đánh giá ngưỡng chấp nhận (`test_prove_grading_eval.py`):**
  - `false_pass_rate = 0.0` (đạt yêu cầu `== 0`) — toàn bộ 4/4 case `FAKE` bị chấm `0.0` điểm; 4/4 case `OFF_TOPIC` bị chấm `0.0` điểm; 4/4 case `SUPERFICIAL` đạt trung bình `1.2` điểm; 4/4 case `PARTIAL_SKIP` (bỏ câu `q3`) đạt trung bình `66.8` điểm và bị chặn không đạt.
  - `correct_pass_rate = 1.0` (đạt yêu cầu `>= 0.85`), điểm trung bình `97.4/100`.

![Biểu đồ kết quả Golden Eval Prove Mode v2 với LLM thật](../evidence/prove_v2_live_screenshots/00_prove_eval_live_chart.png)

---

## 3. Bằng chứng Kiểm thử E2E Live trên Docker Stack & Giao diện Web

Các container `focusflow-backend` và `focusflow-frontend` được khởi động lại với cấu hình `LLM_BASE_URL=http://127.0.0.1:8045` và `gemini-4-hydrogen-{low,medium,high}`, sau đó Playwright thực thi toàn bộ kịch bản end-to-end trên `http://localhost:3000`.

### 3.1. Tạo Lộ trình AI thật & Kích hoạt Lịch chính thức

- Người dùng test đăng ký qua OTP Mailpit, cấu hình quỹ giờ Mode A/B (`Busy Pro`), tạo mục tiêu *"PostgreSQL Indexing & ACID Transactions"* (hạn chót 7 ngày), trả lời Clarification và chạy pipeline AI thật để tạo 5 cột mốc, 11 phiên học (`720` phút) và bấm Apply thành `OfficialSchedule` `ACTIVE`.

![Lộ trình PostgreSQL Indexing & ACID Transactions đã kích hoạt OfficialSchedule](../evidence/prove_v2_live_screenshots/01_official_roadmap_applied.png)

### 3.2. Prove Mode v2 — Chặn khi chưa hoàn thành nhiệm vụ cột mốc

- Khi mở Prove Mode trên **Chặng #1 (*Đọc hiểu EXPLAIN ANALYZE và chi phí truy vấn*)** lúc 2 nhiệm vụ chưa hoàn tất, hệ thống chặn ngay ở tầng nghiệp vụ và hiển thị đúng danh sách nhiệm vụ còn thiếu: *"Nắm vững cấu trúc Execution Plan và các kiểu quét dữ liệu, Thực hành đọc EXPLAIN ANALYZE và phân tích chi phí I/O, Buffers."*

![Prove Mode chặn làm bài khi cột mốc còn nhiệm vụ chưa hoàn thành](../evidence/prove_v2_live_screenshots/02_prove_blocked_incomplete_tasks.png)

### 3.3. Prove Mode v2 — Sinh câu hỏi từ LLM thật & Chấm điểm từng câu (`NEEDS_REVIEW`, Khóa 24h)

- Sau khi hoàn thành toàn bộ nhiệm vụ của Chặng #1 và Chặng #2, LLM thật sinh 3 câu hỏi theo 3 vai trò (`Hiểu bản chất`, `Ví dụ & lỗi sai`, `Vận dụng`):
  1. Cây thực thi `EXPLAIN ANALYZE`, `cost` vs `actual time`, `Seq Scan` vs `Index Scan` vs `Bitmap Scan`.
  2. Ví dụ lỗi đọc `BUFFERS` (`shared hit`, `shared read`, `temp read/written`).
  3. Phân tích tình huống chọn `Seq Scan` ở độ chọn lọc 35% trên bảng 10 triệu dòng.
- Khi nộp bài với câu 1 sơ sài và câu 2, 3 yếu/chưa có kinh nghiệm, bộ chấm trả **`NEEDS_REVIEW` — `10/100` điểm**:
  - Câu 1 (`CONCEPTUAL`): `10/40` (`MISSING_FOUNDATION`)
  - Câu 2 (`EXAMPLE`): `0/30` (`MISSING_FOUNDATION`)
  - Câu 3 (`APPLICATION`): `0/30` (`LACK_OF_PRACTICE`)
  - Kích hoạt khóa làm lại 24h (`next_attempt_allowed_at: 2026-12-04T12:59:31Z`) và mở card đề xuất buổi ôn tập bù 20 phút.

![3 câu hỏi Prove Mode v2 do LLM thật sinh cho Chặng #1](../evidence/prove_v2_live_screenshots/04_prove_questions_generated.png)

![Kết quả Prove Mode v2 NEEDS_REVIEW 10/100 với chi tiết từng câu và lỗi hổng](../evidence/prove_v2_live_screenshots/05_prove_failed_cooldown_remediation.png)

### 3.4. Đề xuất & Áp dụng Buổi ôn tập bù (`REVISION_INSERT`)

- Bấm **Đề xuất buổi ôn tập bù**, hệ thống dựng bản nháp `REVISION_INSERT` 20 phút vào khung giờ trống gần nhất (`20:30 ngày 03/12/2026 — bản nháp, chưa ghi vào lịch`), không đụng chạm lịch chính thức hiện tại.
- Sau khi bấm **Áp dụng vào lịch**, buổi ôn được ghi vào lịch và hiển thị xác nhận *"Đã thêm buổi ôn tập vào lịch. Hoàn thành buổi ôn trước khi làm lại Prove Mode."*

![Bản nháp đề xuất buổi ôn tập bù REVISION_INSERT lúc 20:30](../evidence/prove_v2_live_screenshots/06_prove_revision_draft_proposed.png)

![Đã áp dụng buổi ôn tập bù vào lịch học chính thức](../evidence/prove_v2_live_screenshots/07_prove_revision_applied.png)

### 3.5. Prove Mode v2 — Chấm Đạt (`PROVEN`) trên Chặng #2

- Trên **Chặng #2 (*Cơ chế B-Tree Index và tối ưu truy vấn đơn*)**, LLM thật sinh 3 câu hỏi về cấu trúc Root/Internal/Leaf B-Tree, truy vấn non-sargable vs Sargable Query, và thiết kế Composite Covering Index (`INCLUDE`) + Visibility Map cho `Index Only Scan`.
- Khi nộp câu trả lời kỹ thuật đầy đủ, bộ chấm đánh giá đạt **`PASSED` (`ĐÃ KIỂM CHỨNG (PROVEN)`) — `100/100`** (`40/40`, `30/30`, `30/30`).

![Kết quả Prove Mode v2 Đã kiểm chứng PROVEN 100/100 trên Chặng #2](../evidence/prove_v2_live_screenshots/08_prove_passed_proven.png)

### 3.6. Tab Năng lực học tập (Mastery Levels & Đến hạn ôn tập)

- Tab **Năng lực học tập** trên `/analytics` hiển thị đầy đủ `8 khái niệm`: 4 khái niệm ở mức `Thành thạo` (`PROFICIENT`, `100%`) và 4 khái niệm ở mức `Cần củng cố` / `Mới bắt đầu` (`NOVICE`, `10%–14.3%`).
- Sau khi mô phỏng trôi qua 24h bằng cách lùi `next_review_at` của các khái niệm `consecutive_passes = 0` thuộc riêng user test về trước hiện tại 2 giờ, mục **Đến hạn ôn tập (4)** hiển thị đúng 4 khái niệm kèm nút **Lên lịch ôn**.

![Tab Mastery hiển thị 8 khái niệm theo level và danh sách Đến hạn ôn tập](../evidence/prove_v2_live_screenshots/09_analytics_mastery_due_reviews.png)

### 3.7. Đánh giá Tuần v3 & Đánh giá Tháng (Live LLM)

- **Đánh giá tuần (`POST /api/v1/evaluation/weekly-reviews/generate-jobs` -> `202`):**
  - Sinh **1 cam kết đo được tự động** (`Hoàn thành ít nhất 3 phiên học trong kỳ tới.`, `completed_sessions_count >= 3`) và **2 đề xuất hành động** từ LLM bám sát phần phản tư (`thứ tự cột trong composite index và phân tích Buffers hit/read`) và khái niệm yếu nhất từ Mastery (`Sequential Scan`).
  - Lọc chính xác số liệu theo roadmap (`4/8` nhiệm vụ trong tuần, `50%` tuân thủ, `2` bài kiểm chứng).
- **Đánh giá tháng (`POST /api/v1/evaluation/monthly-reviews/generate-jobs` -> `202`):**
  - Hiển thị thẻ **Đánh giá tháng 12/2026** với các chỉ số tổng hợp: `Phút học: 0`, `Giữ cam kết tuần: —`, `Prove đạt: 1/2`, `Khái niệm thành thạo: +0` (`4/8` `PROFICIENT`, điểm trung bình Prove `55.0`).

![Đánh giá tuần v3 hiển thị insight tất định, cam kết đo được và gợi ý bám sát phản tư](../evidence/prove_v2_live_screenshots/10_analytics_weekly_review_v3.png)

![Card Đánh giá tháng 12/2026 với tổng hợp Prove đạt 1/2 và các chỉ số tháng](../evidence/prove_v2_live_screenshots/11_analytics_monthly_review.png)

### 3.8. Domino Shift Overrun Banner (Cảnh báo vượt hạn chót)

- Khi tạm dừng lộ trình từ `04/12/2026` đến `13/12/2026` vượt hạn chót `10/12/2026`, `POST /api/v1/roadmaps/{id}/pause` trả về `deadline_exceeded: true`, `deadline_overrun_days: 8` (`projected_end_date: 2026-12-18`), và UI `/roadmaps` hiển thị banner cảnh báo vàng kèm đầy đủ 2 nút hành động: **Tối ưu lại lịch (bản nháp)** và **Tăng giờ rảnh**.

![Banner cảnh báo vượt hạn chót sau Domino Shift kèm hai nút hành động](../evidence/prove_v2_live_screenshots/12_domino_overrun_banner.png)

---

## 4. Các phát hiện phụ & Phạm vi chưa kiểm chứng trong lần chạy này

1. **Cấu hình model mặc định so với gateway `cobhub` hiện tại:**
   - Trong `.env` / `docker-compose.yml`, mặc định `gemini-3.8-flash-{low,medium,high}` trả `404` và `gemini-3.8-flash` trả `503` cooldown trên `cobhub`. Nếu bạn muốn chạy live mặc định với `cobhub` mà không cần override shell, cần cập nhật cấu hình sang `gemini-4-hydrogen-{low,medium,high}` (hoặc kiểm tra lại account pool cho `gemini-3.8-flash` trên gateway).
2. **Quan sát phụ ngoài phạm vi Prove v2 (nguồn học fallback ở Chặng #5):**
   - Trong ảnh [`01_official_roadmap_applied.png`](../evidence/prove_v2_live_screenshots/01_official_roadmap_applied.png), nhiệm vụ cuối ở Chặng #5 (*"Thực hành tái hiện bất thường đồng thời, Deadlock..."*) xuất hiện 3 nguồn học fallback không khớp chủ đề PostgreSQL (`Pandas Official Documentation`, `Angular 21 Docs`, `Sách Fluent Python`). Lỗi này nằm ở bước sinh/lọc learning resources của Task Decomposer, không nằm trong 5 phase vừa triển khai; được ghi nhận để bạn theo dõi riêng.
3. **Điểm mô phỏng trong kịch bản test:**
   - Do chính sách Leitner đặt `fail_interval_days = 1` (`next_review_at = now + 1 ngày`), kịch bản test đã chạy một lệnh `UPDATE` trực tiếp trên các dòng `consecutive_passes = 0` của riêng tài khoản test để kiểm chứng hiển thị mục *Đến hạn ôn tập (4)* ngay lập tức mà không chờ 24 giờ thực tế.
   - Ở thời điểm chụp Weekly/Monthly Review, phiên học mở thử nghiệm trên `/workspace` chưa bấm kết thúc trên UI nên `completed_sessions_count = 0` (`NO_PRACTICE`), phản ánh đúng số liệu thực trong DB; phiên này đã được đóng hợp lệ (`EARLY_STOP`) ngay trước bước test Domino Shift.
4. **Hạng mục chưa chạy lại trong phiên này:**
   - Toàn bộ unit/integration pytest (`1382 pass, 2 fail` pre-existing ở payment/session heartbeat) và frontend unit tests (`946/946`) đã được chạy ở phiên trước khi kiểm thử live này; phiên này tập trung chạy live LLM (`prove_grading_eval --live`) và live E2E Playwright trên Docker stack.
   - Bộ golden eval cho workflow `MONTHLY` và việc bấm nút `Lên lịch ôn` trực tiếp từ tab Mastery (cũng dùng cùng cơ chế `REVISION_INSERT` đã xác minh ở mục 3.4) chưa chạy kịch bản tự động riêng.
