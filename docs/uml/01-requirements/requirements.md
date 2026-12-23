# Bước 1 — Thu thập và phân loại yêu cầu

> **Đầu vào**: SRS v1.3 (nội dung v1.4 CCB, `docs/srs/srs-v1.3.md`), đề xuất `docs/srs/proposals/2026-12-*.md`, code đang chạy (`backend/src/*/presentation`, migration head `0026_pdpl_compliance`).
> **Kỹ thuật**: tách mỗi câu thành một yêu cầu, gán loại FR / NFR / BR. NFR không thành use case; BR dùng ở đặc tả (bước 3), state machine (bước 10) và ràng buộc dữ liệu (bước 9).
> **Đầu ra**: ba bảng dưới đây, là nguồn cho Use Case (bước 2) và ma trận truy vết (bước 11).

## 1.1 Yêu cầu chức năng (FR)

Nhóm theo 6 phân hệ của bộ UML. Cột **UC** chỉ use case hiện thực yêu cầu (chi tiết ở `03-specification/00-use-case-catalog.md`).

| Mã | Yêu cầu (rút gọn) | Phân hệ | UC |
|---|---|---|---|
| FR-AUTH-001 | Khách đăng ký tài khoản Người học (xác minh email bằng OTP) | Tài khoản | UC-ACC-01 |
| FR-AUTH-002 | Đăng nhập, làm mới phiên (RTR), đăng xuất; đăng nhập Google | Tài khoản | UC-ACC-02 |
| FR-AUTH-003 | Cập nhật hồ sơ cá nhân và múi giờ IANA | Tài khoản | UC-ACC-05 |
| FR-AUTH-004 | Tự đặt lại mật khẩu qua email | Tài khoản | UC-ACC-03 |
| FR-AVAIL-001 | Cấu hình thời gian rảnh Mode A (giờ/ngày) | Tài khoản | UC-ACC-06 |
| FR-AVAIL-002 | Cấu hình Mode B (khung giờ + mức năng lượng), kiểm tra slot-fit | Tài khoản | UC-ACC-06 |
| FR-AVAIL-003 | Mô hình rảnh hợp nhất đa lộ trình, trừ khoảng bận Google | Tài khoản / Thực thi | UC-ACC-06, UC-EXEC-09 |
| FR-PROFILE-001 | Hồ sơ thói quen + bộ nhớ người học 4×3, người học kiểm soát | Tài khoản / Thích ứng | UC-ACC-07, UC-ADAPT-06 |
| FR-PROFILE-002 | Đóng và xóa vĩnh viễn tài khoản (quyền được lãng quên) | Tài khoản | UC-ACC-09 |
| FR-QUOTA-001 | Kiểm soát hạn ngạch AI, làm mới định kỳ | Tài khoản | UC-ACC-12 |
| FR-QUOTA-002 | Nâng cấp Premium, xử lý webhook thanh toán, hạ cấp gói | Tài khoản | UC-ACC-10, UC-ACC-11, UC-ACC-12 |
| FR-GOAL-001 | Nhập mục tiêu học tập ban đầu | Lập kế hoạch | UC-PLAN-01 |
| FR-GOAL-002 | Hỏi-đáp làm rõ ngữ cảnh với AI | Lập kế hoạch | UC-PLAN-01 |
| FR-GOAL-003 | Nạp tài liệu, đường ống RAG lai | Lập kế hoạch | UC-PLAN-02 |
| FR-PLAN-001 | Sinh và duyệt cột mốc (cấp 1) | Lập kế hoạch | UC-PLAN-03 |
| FR-PLAN-002 | Tách sinh Roadmap (AI) và xếp `schedule_blocks` (tất định), What-if | Lập kế hoạch | UC-PLAN-04, UC-PLAN-06 |
| FR-PLAN-003 | Xem, sửa, áp dụng đề xuất lịch | Lập kế hoạch | UC-PLAN-05 |
| FR-PLAN-004 | Tạo lộ trình thủ công | Lập kế hoạch | UC-PLAN-07 |
| FR-PLAN-005 | Cổng kiểm định lịch 3 tầng | Lập kế hoạch | UC-PLAN-09 |
| FR-PLAN-006 | Quản lý danh mục, sửa thông tin, lưu trữ lộ trình | Lập kế hoạch | UC-PLAN-08 |
| FR-TASK-001 | Quản lý Task, micro-stepping, đánh dấu hoàn thành | Lập kế hoạch / Thực thi | UC-PLAN-10, UC-EXEC-03, UC-EXEC-06 |
| FR-TASK-002 | Hàng đợi Backlog Recovery, xếp ưu tiên | Thực thi | UC-EXEC-02 |
| FR-TASK-003 | Quan hệ tiên quyết, kiểm soát DAG | Lập kế hoạch | UC-PLAN-10, UC-PLAN-09 |
| FR-SCHEDULE-001 | Hiển thị lịch chính thức, dời lịch thủ công | Thực thi | UC-EXEC-01, UC-EXEC-02 |
| FR-SESSION-001 | Phiên học tập trung, Today Focus, MVS | Thực thi | UC-EXEC-01, UC-EXEC-04, UC-EXEC-05 |
| FR-SESSION-002 | Bắt buộc đúc kết (anti-gaming), check-in | Thực thi | UC-EXEC-04, UC-EXEC-05 |
| FR-SESSION-003 | Dừng sớm, thoát, phục hồi, tự đóng phiên, bổ sung đúc kết | Thực thi | UC-EXEC-04, UC-EXEC-07 |
| FR-CALENDAR-001 | Xuất tệp `.ics` | Thực thi | UC-EXEC-10 |
| FR-CALENDAR-002 | Kết nối Google (inbound freeBusy), luồng WebCal (outbound) | Thực thi | UC-EXEC-08, UC-EXEC-09, UC-EXEC-10 |
| FR-CALENDAR-003 | Đặt lại token WebCal | Thực thi | UC-EXEC-10 |
| FR-REPORT-001 | Báo cáo tiến độ định lượng, North Star WRLS | Đánh giá | UC-EVAL-01 |
| FR-REPORT-002 | Đánh giá cuối tuần, phản tư | Đánh giá | UC-EVAL-04 |
| FR-REPORT-003 | Prove Mode, Skill Mastery, Mistake Intelligence, ôn tập | Đánh giá | UC-EVAL-02, UC-EVAL-03 |
| FR-ADAPT-001 | Quét quá hạn tất định, email, ngân sách dời lịch tuần | Thích ứng | UC-ADAPT-05, UC-ADAPT-03 |
| FR-ADAPT-002 | Phục hồi quá hạn cửa sổ trượt, tải thích ứng | Thích ứng | UC-ADAPT-03 |
| FR-ADAPT-003 | Ngắt mạch STALLED, chống trì hoãn, Reset Ritual | Thích ứng / Thực thi | UC-ADAPT-03, UC-ADAPT-04, UC-EXEC-02, UC-EXEC-06 |
| FR-PAUSE-001 | Tạm dừng / tiếp tục lộ trình | Thích ứng | UC-ADAPT-01, UC-ADAPT-02 |
| FR-PAUSE-002 | Thuật toán Domino Shift | Thích ứng | UC-ADAPT-01, UC-ADAPT-02 |
| FR-AI-001 | Kiểm tra schema đầu ra AI, thử lại | Xuyên suốt | Mọi UC có actor LLM |
| FR-AI-002 | Hard timeout 55 s, dự phòng | Xuyên suốt | Mọi UC có actor LLM |
| FR-ADM-001 | Đăng nhập quản trị, RBAC, phiên tuyệt đối 8 giờ | Quản trị | UC-ACC-02 |
| FR-ADM-002 | Quản lý người dùng, gói, hạn ngạch, đối soát thanh toán | Quản trị | UC-ADM-01, UC-ADM-02, UC-ADM-03 |
| FR-ADM-003 | Dashboard vận hành, tiêu thụ AI, doanh thu | Quản trị | UC-ADM-04 |

**Yêu cầu có trong code/đề xuất nhưng chưa có FR trong SRS** — đánh dấu `TODO(spec)`, cần chủ sở hữu SRS bổ sung (AGENTS §3.4):

| Mã tạm | Yêu cầu | Nguồn | UC |
|---|---|---|---|
| FR-X-01 | Đổi mật khẩu khi đang đăng nhập | `ChangePasswordUseCase` | UC-ACC-04 |
| FR-X-02 | Thông báo trong ứng dụng | bảng `notifications`, `ListNotificationsUseCase` | UC-ACC-08 |
| FR-X-03 | Xuất dữ liệu cá nhân (quyền truy cập/di chuyển dữ liệu) | `ExportAccountDataUseCase`, migration 0026 | UC-ACC-13 |
| FR-X-04 | Quản lý đồng ý xử lý dữ liệu và cài đặt riêng tư, xóa bộ nhớ AI | `AcceptConsentsUseCase`, `UpdatePrivacySettingsUseCase`, `PurgeAiMemoryUseCase`, bảng `user_consents` | UC-ACC-14 |
| FR-X-05 | Đánh giá học tập tháng | Đề xuất `2026-12-srs-v1.4-outcome-loop.md` §3 | UC-EVAL-05 |
| FR-X-06 | Cấu hình nhà cung cấp AI | Đề xuất `2026-12-admin-ai-provider-config.md` | UC-ADM-05 |
| FR-X-07 | Quản trị viên cấu hình danh mục và giá gói dịch vụ | Đề xuất `2026-12-admin-billing-catalog.md`, bảng `billing_plan_versions` | UC-ADM-06 |

## 1.2 Yêu cầu phi chức năng (NFR)

Không thành use case. Mỗi NFR được hiện thực ở kiến trúc (bước 10) hoặc thành ràng buộc trong sequence/activity.

| Mã | Yêu cầu | Hiện thực ở |
|---|---|---|
| NFR-PERF-001 | Hard timeout 55 s/lệnh gọi AI, ngân sách nhiều đợt | AI Harness Runtime, `Taskiq` + SSE (sequence AI) |
| NFR-PERF-002 | Độ trễ thao tác giao diện / backend | API FastAPI async, dashboard ≤ 500 ms |
| NFR-SEC-001 | Không rò rỉ bí mật | `.env`, Fernet cho khóa API/OAuth, log không chứa token |
| NFR-SEC-002 | Băm mật khẩu Argon2id, xác thực an toàn | `pwdlib[argon2]`, cookie JWT HttpOnly |
| NFR-SEC-003 | Làm sạch dữ liệu, cô lập ngữ cảnh, chống SSRF | `<user_input>`, `<untrusted_knowledge_context>`, `safe_url_fetcher` |
| NFR-SEC-004 | Phân quyền, bảo mật token WebCal | Kiểm `user_id` (IDOR → 404), WebCal chỉ lưu SHA-256 |
| NFR-AVAIL-001 | Độ sẵn sàng trong đợt thử nghiệm | Docker Compose 4 container, Supervisord |
| NFR-UX-001 | Responsive 375–1024 px | Angular + Tailwind |
| NFR-UX-002 | Tiếp cận web (Lighthouse ≥ 90) | PrimeNG, ARIA |
| NFR-AI-001 | Đầu ra JSON có cấu trúc nghiêm ngặt | `OutputEngine`, Tier 1 schema |
| NFR-AI-002 | Ngắt mạch dịch vụ AI | `circuit_breaker.py` |
| NFR-AI-003 | Bộ đánh giá AI tự động | `backend/tests/helpers/`, golden eval |

## 1.3 Quy tắc nghiệp vụ (BR)

| Mã | Quy tắc | Dùng ở |
|---|---|---|
| BUSR-01 | Định danh bắt buộc trước khi tạo kế hoạch | UC-PLAN-01 tiền điều kiện |
| BUSR-02 | AI chỉ tạo `ScheduleProposal(DRAFT)`; chỉ Apply của Người học ghi `OfficialSchedule` | UC-PLAN-04/05, state `ScheduleProposal` |
| BUSR-03 | Trần thời gian rảnh cứng kiểm ở backend | UC-PLAN-09 Tầng 2 |
| BUSR-04 | Soft Overflow ≤ 30 phút phải được xác nhận | UC-PLAN-05, UC-EXEC-02 |
| BUSR-05 | Dung lượng đa lộ trình, không trùng lịch | UC-PLAN-09 |
| BUSR-06 | Quá hạn phát hiện tất định, chỉ gắn cờ + email, không tự dời | UC-ADAPT-05, state `Task` |
| BUSR-07 | Domino Shift khi tạm dừng, không tăng `reschedule_count` | UC-ADAPT-01/02 |
| BUSR-08 | Đồng bộ lịch 2 chiều có kiểm soát, bảo mật WebCal | UC-EXEC-08/09/10 |
| BUSR-09 | Bảo toàn dữ liệu khi gián đoạn phiên, ngoại lệ MVS | UC-EXEC-04/05/07, state `StudySession` |
| BUSR-10 | Hạn ngạch AI RESERVE → COMMIT/RELEASE/EXPIRE, quyền riêng tư AI | Mọi UC có LLM, state `AIQuotaReservation` |
| BUSR-11 | RBAC quản trị, nhật ký kiểm toán | UC-ADM-*, bảng `audit_logs` |
| BUSR-12 | AI Review không thay đổi lịch | UC-EVAL-04/05 |
| OS-01 | Ranh giới `CANCELLED` / `PARTIAL_COMPLETED`, ngoại lệ MVS | state `StudySession` |
| OS-02 | FREE: 3 lộ trình `ACTIVE`, 30 lượt AI/tháng; PREMIUM: 15 / 300 | UC-PLAN-01, UC-ACC-12 |
| OS-03 | Apply khi đã có lịch: Merge / Future Shift | UC-PLAN-05 |
| OS-04 | EDF khi hạ cấp hoặc xung đột đa lộ trình | UC-ACC-12, UC-ADM-02 |
| OS-05 | Token WebCal 32 byte hex, lưu SHA-256 | UC-EXEC-10 |
| OS-06 | Mode A: 0,5–14 giờ/ngày | UC-ACC-06 |
| OS-07 | Heartbeat 60 s, chốt phiên sau 5 phút mất tín hiệu | UC-EXEC-07 |
| OS-08 | Exponential backoff + full jitter cho lỗi AI 429/503 | AI Harness Runtime |
