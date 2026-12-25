# Nhật ký lỗi FocusFlow

| ID | Tái hiện | Kiểm thử hồi quy | Trạng thái |
|---|---|---|---|
| BUG-W4-01 | Lịch đích FocusFlow xuất hiện trong danh sách nguồn FreeBusy sau OAuth hoặc từ dữ liệu đã lưu | `test_handle_google_calendar_oauth_callback_use_case` và `test_weekly_availability_snapshot_mode_b_with_external_busy_blocks` | Đã kiểm bằng adapter giả lập Google |
| BUG-W4-02 | Lúc 00:05 tại Việt Nam, task của hôm qua theo giờ địa phương bị bỏ sót hoặc ca xuyên đêm còn chạy bị cảnh báo | `test_overdue_uses_learner_day_and_exempts_ongoing_overnight_task` | Đã kiểm bằng đồng hồ cố định |
| BUG-W4-03 | Sweeper đưa task về backlog nhưng không đồng bộ lịch của task | `test_sweep_abandoned_session_sets_pending_takeaway_and_returns_incomplete_tasks_to_backlog` | Đã kiểm lời gọi qua Planning port |
| BUG-W4-04 | Ca 23:00–02:00 chồng ca 01:00–03:00 ngày kế tiếp | `test_mode_b_checks_overnight_overlap_across_days` | Đã kiểm giao ngày, giao tuần và hai ca kề nhau |
| BUG-W4-05 | Client khai thời lượng vượt thời gian trôi qua hoặc gửi Key Takeaway vượt 5.000 ký tự | `test_rejects_reported_time_more_than_five_minutes_ahead`, `test_rejects_oversized_takeaway_note` | Đã kiểm validation domain |
| BUG-W4-06 | Dashboard nháy trạng thái trống khi đang tải và khi API trả 503 | `DashboardComponent`, kịch bản đang tải → lỗi → thử lại | Đã kiểm bằng Vitest |

Các thay đổi ở trên thuộc working tree sau baseline `ebe5467`. Bổ sung hash từ PR thực tế sau khi merge. Ghi lỗi UAT khi có ca tái hiện, người xác minh và bằng chứng xác nhận sau sửa.

## Plan Rubric 3 ngày — 04/12/2026

| ID | Mô tả / nguyên nhân | Sửa và kiểm chứng | Commit |
|---|---|---|---|
| RUBRIC-WP1-01 | Dockerfile dùng `uv sync --frozen` nhưng không COPY uv.lock; nhánh fallback sync không frozen che lỗi | COPY lockfile, bỏ fallback; đã kiểm diff. Chưa build image do Docker không chạy được trong phiên | Chưa commit |
| RUBRIC-WP1-02 | Test budget 2 ms đo trung bình dưới instrumentation coverage; số CI 3,594 ms là theo plan, chưa tái hiện CI ở phiên này | Warm-up 20 lần, median 200 lần; marker perf; gate chạy perf riêng không coverage. Test perf local xanh; ngưỡng 2 ms và coverage 95% giữ nguyên | Chưa commit |
| RUBRIC-WP1-E2E | Workflow 7/9, Apply 500, Quick Drawer và manual proposal theo plan | Chưa tái hiện; Docker không khởi động, frontend chưa có dependencies, mạng bị hạn chế. Không sửa test bằng suy đoán, không skip hay tuyên bố đã vá | Chưa sửa |

## Tiếp tục 04/12/2026

| ID | Nguyên nhân / bằng chứng | Sửa / hồi quy | Trạng thái |
|---|---|---|---|
| RUBRIC-FE-01 | 18 test còn kỳ vọng UC/mã kỹ thuật, nhãn cũ hoặc toast đã chuyển sang inline; FE source hiện tại dùng tiếng Việt/inline | Cập nhật assertion đúng contract hiện hữu, giữ kiểm tra state/navigation/error và số test; 955/955 xanh sau thêm 5 test admin | Đã kiểm local, chưa commit |
| RUBRIC-BUILD-01 | Production build SIGABRT; crash report có native LMDB EnvWrap::openEnv/invalid free. Không chỉ lỗi Node version: đã thử Node 22 | Production build và gate dùng CI=true để áp dụng cùng chính sách disk cache như GitHub. Không thay optimization/budget. Frontend-static gate xanh | Đã kiểm local, chưa CI |
| RUBRIC-RESTORE-01 | restore direct bỏ qua DATABASE_URL host/port/credential; test tái hiện fail | Parse URI sang libpq env, không in secret/argv; test đi từ fail sang pass | Đã kiểm stub, chưa DB restore thật |
| RUBRIC-RESTORE-02 | Tên DB chưa ràng buộc khi nội suy vào SQL; test tên bất thường đi qua | Chỉ chấp nhận identifier 1–63 ký tự an toàn trước SQL | Đã kiểm stub |
| RUBRIC-ADMIN-KEY-01 | Validation FastAPI mặc định có thể echo input api_key khi payload không hợp lệ | Route class lọc lỗi 422; test key vượt giới hạn không nằm trong response | Đã kiểm API mock |
| RUBRIC-ADMIN-KEY-02 | Blank key lần đầu có thể làm mất key env; đổi host có thể gửi key cũ sang đích khác | Giữ key cùng provider/host; đổi provider/host yêu cầu nhập lại hoặc clear; test riêng | Đã kiểm unit/API mock |

E2E và PostgreSQL/Redis vẫn chờ Docker. Các test tool mới dùng FIXTURE, không tính là minh chứng staging hay người dùng thật.

### WP6.7 — Hydrogen/UNPRICED

- Tái hiện: calculate_cost_accounting(1M,1M,Hydrogen,2026-12-04) trả 4.50 thay vì 9; model lạ bị gán giá 3.8; summary thiếu dấu hiệu chi phí chưa biết. Ba test trước sửa đều fail.
- Đã sửa registry/model/date, optional quote theo workflow, metadata và summary UNPRICED; checkpoint có known-zero vẫn COMPLETE. API cho lưu model lạ không giá và trả UNPRICED; giá partial bị 422, tier model khác không dùng quote model chính.
- Migration 0022 SQL offline up/down đã chuẩn bị; chưa chạy PostgreSQL thật, không coi offline SQL là round-trip DB.

## Đợt thực thi QA 14/12/2026 (API + Chrome 10-Profile UAT)

Cập nhật 23/12/2026 theo [kiểm tra sau sửa UAT/SUS](uat-sus-report/findings.md). Trạng thái local chỉ phản ánh các ca đã chạy lại, không thay đổi kết quả thực thi lịch sử.

Các lỗi đang mở từ các đợt trước được giữ nguyên trạng thái `OPEN`: `DEF-QA-001`, `DEF-QA-002`, `QA-GATE-01`.

| ID | Loại | Mức độ | Trạng thái | Testcase / Phạm vi | Mô tả & Kết quả thực tế |
|---|---|---|---|---|---|
| `DEF-QA-003` | PRODUCT | P2 | FIXED (local) | `BB-FR-AUTH-003-6C8D0049` | PATCH hồ sơ với tên toàn dấu cách trả 422 sau khi cắt khoảng trắng. |
| `DEF-QA-004` | TESTCASE | P2 | CORRECTED | `BB-FR-AVAIL-001-8D7F3EC6` | OS-06 quy định 0,5–14 giờ/ngày. 12,05 và 14 giờ hợp lệ (200), 14,01 giờ trả 422. Bỏ kỳ vọng tối đa 12 giờ. |
| `DEF-QA-005` | PRODUCT | P2 | FIXED (local) | `BB-FR-PLAN-004-BFE14B0D` | Đề xuất thủ công 10 phút trả 422 với MANUAL_TASK_DURATION_OUT_OF_BOUNDS. 15 phút tạo bản nháp (201). |
| `DEF-QA-006` | PRODUCT | P2 | FIXED (local) | `BB-FR-PLAN-006-6E7F0D05` | PATCH đổi tên sau lưu trữ trả 422. GET lại giữ nguyên tên và trạng thái ARCHIVED. |
| `DEF-QA-007` | PRODUCT | P2 | FIXED (local) | `BB-FR-TASK-001-7F715000` | Complete lặp khi lộ trình còn ACTIVE trả 409 INVALID_TASK_STATE và giữ nguyên completed_at. |
| `DEF-QA-008` | PRODUCT | P2 | FIXED (local) | `BB-NFR-UX-001-1E4F918D` | Chromium ở 768px đo scrollWidth 753px trên /roadmaps, /workspace, /schedule và /analytics với API mô phỏng. |
| `ENV-QA-001` | ENV | P2 | OPEN | `BB-FR-PROFILE-002-C0CD774B`, `BB-FR-QUOTA-002-F28C05D2`, `BB-FR-QUOTA-002-848740AD`, `BB-FR-QUOTA-002-8896460A` | Cấu hình QA Docker `FREE_BETA` vô hiệu hóa billing checkout (`422`) và thiếu biến môi trường secret webhook (`PAYOS_CHECKSUM_KEY`, `PAYMENT_WEBHOOK_SECRET` chưa đặt → `503`). |

## Bộ hộp đen nghiệp vụ lõi 22/12/2026

| ID | Mức độ | Trạng thái | Testcase | Mô tả |
|---|---|---|---|---|
| `DEF-T07` | Low | FIXED | `BB-AVL-05` (`backend/tests/integration/test_blackbox_core_flows.py`), `test_weekly_minimum_is_checked_before_rounding` | `PUT /api/v1/availabilities/me` nhận tổng tuần 0,99 giờ → `200` thay vì `422`. `WeeklySchedule.validate_invariants` so ngưỡng 1,0 giờ sau khi `calculate_total_weekly_hours` đã làm tròn một chữ số. Đã sửa: so ngưỡng trên tổng chưa làm tròn (cả Mode A và B); chưa commit. |
| `DEF-T08` | Low | FIXED | `test_weekly_capacity_is_not_derived_from_rounded_hours` | `weekly_capacity_minutes` gửi sang Planning được tính từ tổng giờ đã làm tròn một chữ số (2,25 giờ → 132 phút thay vì 135). Đã sửa bằng `WeeklySchedule.calculate_total_weekly_minutes`; chưa commit. |
| `DEF-T09` | Medium | FIXED | `prove-webcal-admin.spec.ts` (FE-FUNC-01), `roadmap-node-detail-dialog.component.spec.ts` | Hoàn thành task cuối chuyển lộ trình sang `COMPLETED`; UI coi là chỉ đọc nên ẩn nút Prove Mode, cột mốc cuối không kiểm chứng được dù backend cho phép (FR-REPORT-003). Đã sửa bằng input `canProve` tách khỏi `readOnly`, chỉ khóa khi `ARCHIVED`; chưa commit. |
