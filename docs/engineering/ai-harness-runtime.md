# FocusFlow Shared AI Harness Runtime

## Phạm vi Phase 1–4

Runtime dùng chung nằm trong `shared_kernel/application/harness`. PostgreSQL là nguồn chân lý cho
`workflow_runs` và `workflow_step_executions`; Redis chỉ giữ circuit state và kênh realtime. Mọi
provider thật phải đi qua quota `RESERVE → COMMIT/RELEASE/EXPIRE`, structured-output validation và
circuit breaker. Production runtime (`backend/src/`) là zero-mock; unit/golden eval trong CI chạy
offline bằng test stubs tại `backend/tests/helpers/` cùng deterministic embedding 768 chiều, còn
E2E chạy qua container HTTP LLM stub `backend/tests/e2e_stub/server.py`.

Các feature flag rollout theo thứ tự:

1. `AI_HARNESS_V2_ENABLED`
2. `KNOWLEDGE_RAG_ENABLED`
3. recovery workflow
4. `LEARNER_MEMORY_ENABLED`

Job đã tạo trên đường cũ được phép hoàn tất trên đường cũ. Không bật đồng loạt các flag trước khi
gate của increment tương ứng xanh.

## Kiến trúc Cổng Kiểm định & Bộ nhớ Học tập (Tinh gọn Production)

- **Deterministic Gates trên đường nóng (0 LLM gate call)**:
  - Giai đoạn Milestone (`validate_adaptive_milestones`) kiểm tra tất định tính đầy đủ của các
    trường sư phạm, thứ tự `sequence_order` liên tục, không trùng `required_concepts`
    (`DUPLICATE_REQUIRED_CONCEPT`) và không đảo ngược thứ tự đồ thị tiên quyết `REQUIRES`
    (`PREREQUISITE_ORDER_INVERSION`).
  - Giai đoạn Task & Schedule kiểm tra tất định độ phủ outcome/concept (`validate_task_coverage`),
    Tier 1 Schema/Bounds và Tier 2 `SpatioTemporalRuleEngine` + DAG acyclicity (fail-closed, tối đa
    2 vòng self-correction retry trong cùng quota reservation).
  - Hệ thống đã loại bỏ hoàn toàn `Dual Quality Critics` và `Quality Arbiter` khỏi runtime; khóa
    prompt sản phẩm (`backend/prompts.lock`) gồm đúng 12 prompt (7 `planning` + 4 `evaluation` + 1
    `shared_kernel`).
- **Tier 3 Pedagogical Judge (Advisory-Only & Offline Eval)**:
  - Mặc định tắt trên đường nóng production (`ENABLE_TIER3_JUDGE=false`, trả `judge_skipped=True` và
    `judge_status="SKIPPED"` để giữ tương thích ngược hợp đồng OpenAPI/Frontend).
  - Khi được bật tường minh (offline evaluation / sampling), Judge chạy với trần timeout độc lập
    `<= 10s` (`TIER3_JUDGE_TIMEOUT_SECONDS=10.0`), cơ chế Fail-Open, chỉ đóng vai trò tham vấn mềm:
    không kích hoạt retry sinh lại lịch và không chặn thao tác `ApplyScheduleProposal`.
- **Trạng thái nguồn ghi Learner Memory**:
  - `EXPLICIT` (`CONFIRMED`, `confidence=1.0`) được trích xuất tất định từ câu trả lời Clarification
    của người học (0 LLM call).
  - `OBSERVED` được ghi từ bằng chứng thực thi cụ thể (`ProveMode`, `WeeklyReview`).
  - `INFERRED` memory giữ nguyên quy ước miền trong thiết kế dữ liệu nhưng **chưa bật writer tự động
    ở giai đoạn hiện tại** (thuộc lộ trình mở rộng tương lai khi đủ telemetry thực tế).

## Invariant bắt buộc

- AI chỉ đề xuất; lịch sinh ra luôn là `ScheduleProposal(DRAFT)` và chỉ learner Apply mới tạo lịch
  chính thức.
- Context có đúng năm tầng và không nhận lịch sử `study_sessions`, `study_notes` hoặc
  `schedule_change_logs` dạng thô.
- URL ingestion kiểm DNS trước request và sau mỗi redirect; địa chỉ non-global bị quarantine.
- Nội dung retrieval luôn được escape và bọc trong `<untrusted_knowledge_context>`.
- `EXPLICIT` luôn confirmed; `INFERRED` (lộ trình tương lai, hiện chưa bật writer tự động) yêu cầu
  ít nhất 3 mẫu, confidence từ 0.7 và 7 evidence record khi kích hoạt.
- Task completion đơn thuần không phải bằng chứng concept mastery.
- Reset Profile cần xác nhận rõ, xóa memory/mastery nhưng không xóa lịch sử phiên học.

## Verification

```bash
cd backend
uv run ruff check .
uv run ruff format --check .
uv run mypy --strict src
uv run lint-imports
uv run pytest -q

cd ../frontend
pnpm exec ng lint
pnpm exec ng test --watch=false
pnpm exec ng build --configuration production
```

Dời lịch quá hạn (`OVERDUE_RECOVERY`, UC-23) tốn 1 lượt AI. AI chỉ chọn mức tải ngày, độ dài buổi học và viết lời giải thích; solver tất định quyết định mọi giờ học. Lỗi ở bất kỳ bước nào đều RELEASE lượt AI và không lưu bản nháp. Nếu lịch xếp được khác với chiến lược AI chọn, lời giải thích của AI được thay bằng câu do hệ thống tính.

Golden AI dataset v2 có 120 scenario trên `PLAN_CREATION`, `OVERDUE_RECOVERY` và `WEEKLY_REVIEW`.
CI chấm 10 metric bằng deterministic/code grader. EVAL-07 latency, EVAL-08 cost và memory precision
từ phản hồi learner không được suy diễn từ CI; chúng chỉ lấy từ staging telemetry.

## Schema

Chuỗi migration Phase 1–4 đưa schema từ 28 lên 35 bảng (2 workflow, 2 knowledge và 3 learner
intelligence), và các migration tiếp theo đến `0028_drop_notification_prefs` nâng tổng schema hiện tại lên
40 bảng (15 `account`, 10 `planning`, 5 `execution`, 4 `evaluation`, 6 `shared_kernel`). Kiểm cả
upgrade database trống và downgrade/upgrade trước release. Không sửa trực tiếp
`docs/database/schema.sql`; artifact này chỉ được sinh lại bằng script dump schema (`scripts/dump_schema.sh`).
