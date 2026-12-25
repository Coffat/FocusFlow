# FocusFlow — Danh mục Use Case chuẩn hóa

> Phiên bản UML: **v3 (19/12/2026)** — bổ sung UC-ACC-13, UC-ACC-14 (PDPL, migration 0026) và UC-ADM-06 (danh mục gói) vào bộ v2.
> Căn cứ: SRS `docs/srs/srs.md` (nội dung v1.4 CCB), đề xuất `docs/srs/proposals/2026-12-srs-v1.4-outcome-loop.md`, `docs/srs/proposals/2026-12-admin-ai-provider-config.md`, API thực tế trong `backend/src/*/presentation`.
> Chuẩn: OMG UML 2.5.1 Clause 18, Cockburn *Writing Effective Use Cases* (mức User-Goal 🌊 / Subfunction 🐟).

## 1. Nguyên tắc chuẩn hóa

| # | Nguyên tắc | Áp dụng |
|---|---|---|
| N1 | Mỗi UC = một **mục tiêu** của actor, hoàn thành trong một lần tương tác, có kết quả quan sát được. Tên = *động từ + đối tượng*. | Gộp các thao tác CRUD nhỏ (vd. sửa tên/hạn chót/lưu trữ lộ trình → “Quản lý lộ trình”); tách UC gộp nhiều mục tiêu (vd. SRS UC-08 → tạo đề xuất / áp dụng / What-if). |
| N2 | Không tạo UC cho bước nội bộ hoặc dọn dẹp hạ tầng. | “Thu hồi giữ chỗ quota quá hạn”, “Đặt lại ngân sách dời lịch tuần”, “Quét outbox” → Business Rule trong UC liên quan. |
| N3 | Actor nằm ngoài ranh giới hệ thống; thành phần nội bộ (PostgreSQL, Redis, Taskiq, AI Harness) **không** là actor. | Theo SRS §2.3, §3.1. |
| N4 | UC kích hoạt theo thời gian **không** dùng actor giả “Time”; nối với **actor thụ hưởng** và ghi `Trigger: TimeEvent` (SRS §3.1). | Ký hiệu `⏱` trên sơ đồ và trong đặc tả. |
| N5 | `<<include>>` chỉ cho hành vi dùng chung **bắt buộc**; `<<extend>>` chỉ cho hành vi **tùy chọn** có extension point. | `<<include>>` → UC-PLAN-09; `<<extend>>` → UC-PLAN-06, UC-EXEC-06, UC-EVAL-03. |
| N6 | AI không bao giờ tự ghi lịch chính thức. Mọi UC sinh lịch bằng AI kết thúc ở `ScheduleProposal(DRAFT)`; chỉ **UC-PLAN-05 Áp dụng đề xuất lịch học** mới ghi `OfficialSchedule`. | BUSR-02. |

## 2. Tác nhân (Actors)

| Mã | Tác nhân | Loại | Mô tả ngắn |
|---|---|---|---|
| ACT-00 | Khách (Guest) | Người — chính | Chưa có tài khoản/chưa đăng nhập. |
| ACT-01 | Người dùng đã đăng ký (Registered User) | Người — trừu tượng `{abstract}` | Tổng quát hóa của Người học và Quản trị viên. |
| ACT-02 | Người học (Learner) | Người — chính/thụ hưởng | Kế thừa ACT-01; thực hiện toàn bộ chu trình SRL. |
| ACT-03 | Quản trị viên (Administrator) | Người — chính | Kế thừa ACT-01; `role = ADMIN`, phiên tuyệt đối 8 giờ. |
| ACT-04 | Nhà cung cấp LLM (External LLM Provider) | Hệ thống — phụ | Sinh nội dung có cấu trúc qua Shared AI Harness Runtime. |
| ACT-05 | Cổng thanh toán (Payment Gateway) | Hệ thống — phụ / chính (webhook) | PayOS / VNPay / MoMo sandbox. |
| ACT-06 | Dịch vụ lịch ngoại vi (External Calendar Service) | Hệ thống — phụ | Google Calendar (OAuth, freeBusy, push), ứng dụng lịch đọc WebCal/.ics. |
| ACT-07 | Dịch vụ email (Email Notification Service) | Hệ thống — phụ | Gửi mã xác minh, cảnh báo quá hạn. |

## 3. Danh mục Use Case (51 UC, 6 phân hệ)

Ký hiệu mức: **UG** = User-Goal, **SG** = System-Goal (kích hoạt bởi thời gian/hệ thống ngoài), **SF** = Subfunction. `⏱` = Trigger TimeEvent.

### Phân hệ 1 — Tài khoản & Gói dịch vụ (`account`)

| Mã | Tên Use Case | Mức | Actor chính | Actor phụ | Quan hệ |
|---|---|---|---|---|---|
| UC-ACC-01 | Đăng ký tài khoản | UG | Khách | Dịch vụ email | — |
| UC-ACC-02 | Đăng nhập | UG | Người dùng đã đăng ký | — | — |
| UC-ACC-03 | Đặt lại mật khẩu | UG | Người dùng đã đăng ký | Dịch vụ email | — |
| UC-ACC-04 | Đổi mật khẩu | UG | Người dùng đã đăng ký | — | — |
| UC-ACC-05 | Cập nhật hồ sơ cá nhân | UG | Người học | — | — |
| UC-ACC-06 | Cấu hình thời gian rảnh | UG | Người học | — | — |
| UC-ACC-07 | Quản lý bộ nhớ người học | UG | Người học | — | — |
| UC-ACC-08 | Xem thông báo | UG | Người học | — | — |
| UC-ACC-09 | Xóa tài khoản | UG | Người học | Dịch vụ email | — |
| UC-ACC-10 | Nâng cấp gói Premium | UG | Người học | Cổng thanh toán | — |
| UC-ACC-11 | Xử lý kết quả thanh toán | SG | Cổng thanh toán | — | — |
| UC-ACC-12 | Làm mới hạn ngạch và hạ cấp gói hết hạn ⏱ | SG | Người học (thụ hưởng) | — | — |
| UC-ACC-13 | Xuất dữ liệu cá nhân | UG | Người học | — | — |
| UC-ACC-14 | Quản lý quyền riêng tư | UG | Người học | — | — |

### Phân hệ 2 — Lập kế hoạch lộ trình (`planning`)

| Mã | Tên Use Case | Mức | Actor chính | Actor phụ | Quan hệ |
|---|---|---|---|---|---|
| UC-PLAN-01 | Tạo mục tiêu học tập | UG | Người học | Nhà cung cấp LLM | — |
| UC-PLAN-02 | Nạp tài liệu học tập | UG | Người học | Nhà cung cấp LLM | — |
| UC-PLAN-03 | Sinh cột mốc lộ trình bằng AI | UG | Người học | Nhà cung cấp LLM | — |
| UC-PLAN-04 | Tạo đề xuất lịch học bằng AI | UG | Người học | Nhà cung cấp LLM | `<<include>>` UC-PLAN-09 |
| UC-PLAN-05 | Áp dụng đề xuất lịch học | UG | Người học | — | `<<include>>` UC-PLAN-09 |
| UC-PLAN-06 | Mô phỏng kịch bản What-if | UG | Người học | Nhà cung cấp LLM | `<<extend>>` UC-PLAN-04 |
| UC-PLAN-07 | Tạo lộ trình thủ công | UG | Người học | — | `<<include>>` UC-PLAN-09 |
| UC-PLAN-08 | Quản lý lộ trình | UG | Người học | — | — |
| UC-PLAN-09 | Kiểm định lịch học | SF | — (được include) | — | được include bởi 7 UC |
| UC-PLAN-10 | Quản lý công việc học tập | UG | Người học | — | `<<include>>` UC-PLAN-09 |

### Phân hệ 3 — Thực thi học tập & Lịch ngoại vi (`execution`)

| Mã | Tên Use Case | Mức | Actor chính | Actor phụ | Quan hệ |
|---|---|---|---|---|---|
| UC-EXEC-01 | Xem lịch học và Tiêu điểm hôm nay | UG | Người học | — | — |
| UC-EXEC-02 | Dời lịch công việc thủ công | UG | Người học | — | `<<include>>` UC-PLAN-09 |
| UC-EXEC-03 | Đánh dấu hoàn thành công việc | UG | Người học | — | — |
| UC-EXEC-04 | Thực hiện phiên học tập trung | UG | Người học | — | — |
| UC-EXEC-05 | Thực hiện phiên học tối thiểu (MVS) | UG | Người học | — | — |
| UC-EXEC-06 | Chia nhỏ công việc bằng AI | UG | Người học | Nhà cung cấp LLM | `<<extend>>` UC-EXEC-02 |
| UC-EXEC-07 | Tự động chốt phiên học bị gián đoạn ⏱ | SG | Người học (thụ hưởng) | — | — |
| UC-EXEC-08 | Kết nối Google Calendar | UG | Người học | Dịch vụ lịch ngoại vi | — |
| UC-EXEC-09 | Đồng bộ thời gian bận từ lịch ngoại vi ⏱ | SG | Người học (thụ hưởng) | Dịch vụ lịch ngoại vi | — |
| UC-EXEC-10 | Xuất lịch học sang ứng dụng lịch | UG | Người học | Dịch vụ lịch ngoại vi | — |

### Phân hệ 4 — Đánh giá học tập (`evaluation`)

| Mã | Tên Use Case | Mức | Actor chính | Actor phụ | Quan hệ |
|---|---|---|---|---|---|
| UC-EVAL-01 | Xem báo cáo tiến độ học tập | UG | Người học | — | — |
| UC-EVAL-02 | Làm bài kiểm tra cột mốc | UG | Người học | Nhà cung cấp LLM | — |
| UC-EVAL-03 | Lên lịch ôn tập khái niệm | UG | Người học | — | `<<extend>>` UC-EVAL-02 |
| UC-EVAL-04 | Thực hiện đánh giá cuối tuần | UG | Người học | Nhà cung cấp LLM | — |
| UC-EVAL-05 | Xem đánh giá học tập tháng | UG | Người học | Nhà cung cấp LLM | — |

### Phân hệ 5 — Thích ứng lịch trình (`planning` + `evaluation`)

| Mã | Tên Use Case | Mức | Actor chính | Actor phụ | Quan hệ |
|---|---|---|---|---|---|
| UC-ADAPT-01 | Tạm dừng lộ trình | UG | Người học | — | `<<include>>` UC-PLAN-09 |
| UC-ADAPT-02 | Tiếp tục lộ trình | UG | Người học | — | `<<include>>` UC-PLAN-09 |
| UC-ADAPT-03 | Phục hồi công việc quá hạn bằng AI | UG | Người học | Nhà cung cấp LLM | `<<include>>` UC-PLAN-09 |
| UC-ADAPT-04 | Khôi phục lộ trình gián đoạn | UG | Người học | Nhà cung cấp LLM | `<<include>>` UC-PLAN-09 |
| UC-ADAPT-05 | Cảnh báo công việc quá hạn ⏱ | SG | Người học (thụ hưởng) | Dịch vụ email | — |
| UC-ADAPT-06 | Tổng hợp hồ sơ thói quen học tập ⏱ | SG | Người học (thụ hưởng) | — | — |

### Phân hệ 6 — Quản trị hệ thống (`account` + `evaluation` + `shared_kernel`)

| Mã | Tên Use Case | Mức | Actor chính | Actor phụ | Quan hệ |
|---|---|---|---|---|---|
| UC-ADM-01 | Khóa / mở khóa tài khoản người dùng | UG | Quản trị viên | — | — |
| UC-ADM-02 | Điều chỉnh gói và hạn ngạch người dùng | UG | Quản trị viên | — | — |
| UC-ADM-03 | Đối soát giao dịch thanh toán | UG | Quản trị viên | Cổng thanh toán | — |
| UC-ADM-04 | Giám sát vận hành và chất lượng AI | UG | Quản trị viên | — | — |
| UC-ADM-05 | Cấu hình nhà cung cấp AI | UG | Quản trị viên | Nhà cung cấp LLM | — |
| UC-ADM-06 | Cấu hình danh mục gói dịch vụ | UG | Quản trị viên | — | — |

**Tổng**: 14 + 10 + 10 + 5 + 6 + 6 = **51 UC** (44 UG, 6 SG, 1 SF).

## 4. Ma trận truy vết

| UC v2 | SRS UC (UC-01..28) | FR / BUSR chính | Mã cũ (47 UC) |
|---|---|---|---|
| UC-ACC-01 | UC-01 | FR-AUTH-001, BUSR-01 | UC-ACC-01 |
| UC-ACC-02 | UC-02 | FR-AUTH-002, FR-ADM-001 | UC-ACC-02 |
| UC-ACC-03 | (FR-AUTH-004) | FR-AUTH-004 | UC-ACC-03 |
| UC-ACC-04 | — | `TODO(spec)` — có trong API `/change-password`, chưa có FR | — |
| UC-ACC-05 | UC-03 | FR-AUTH-003 | UC-ACC-04 (phần hồ sơ) |
| UC-ACC-06 | UC-03 | FR-AVAIL-001..003 | UC-ACC-04 (phần thời gian rảnh) |
| UC-ACC-07 | UC-03 | FR-PROFILE-001 | UC-ACC-11 |
| UC-ACC-08 | — | `TODO(spec)` — bảng `notifications`, API `/notifications` | — |
| UC-ACC-09 | UC-03 | FR-PROFILE-002 | UC-ACC-05 |
| UC-ACC-10 | UC-04 | FR-QUOTA-002 | UC-ACC-06 |
| UC-ACC-11 | UC-05 | FR-QUOTA-002, BUSR-11 | UC-ACC-07 |
| UC-ACC-12 | UC-06 | FR-QUOTA-001, FR-QUOTA-002, OS-02 | UC-ACC-08, UC-ACC-09, UC-ACC-10 |
| UC-ACC-13 | — | `TODO(spec)` FR-PRIVACY-001 — `ExportAccountDataUseCase` | — |
| UC-ACC-14 | — | `TODO(spec)` FR-PRIVACY-002 — `user_consents`, privacy API | — |
| UC-PLAN-01 | UC-07 | FR-GOAL-001, FR-GOAL-002 | UC-PLAN-01 (phần mục tiêu) |
| UC-PLAN-02 | UC-07 | FR-GOAL-003 | UC-PLAN-01 (phần RAG) |
| UC-PLAN-03 | UC-07 | FR-PLAN-001 | UC-PLAN-01, UC-PLAN-08 |
| UC-PLAN-04 | UC-08 | FR-PLAN-002, FR-AI-001, FR-AI-002 | UC-PLAN-02, UC-PLAN-03 (phần sinh) |
| UC-PLAN-05 | UC-08, UC-23, UC-24 | FR-PLAN-003, BUSR-02, OS-03 | UC-PLAN-03 (phần Apply) |
| UC-PLAN-06 | UC-08 | FR-PLAN-002 (What-if) | UC-PLAN-10 |
| UC-PLAN-07 | UC-09 | FR-PLAN-004 | UC-PLAN-04 |
| UC-PLAN-08 | UC-10 | FR-PLAN-006 | UC-PLAN-05, UC-PLAN-06 |
| UC-PLAN-09 | UC-12 | FR-PLAN-005, BUSR-03/04/05, FR-TASK-003 | UC-PLAN-09 |
| UC-PLAN-10 | UC-11 | FR-TASK-001, FR-TASK-003 | UC-PLAN-07 |
| UC-EXEC-01 | UC-13 | FR-SCHEDULE-001, FR-SESSION-001 | UC-EXEC-01 |
| UC-EXEC-02 | UC-13 | FR-SCHEDULE-001, FR-TASK-002 | UC-EXEC-02 |
| UC-EXEC-03 | UC-13 | FR-TASK-001 | UC-EXEC-03 |
| UC-EXEC-04 | UC-14 | FR-SESSION-001..003, OS-01 | UC-EXEC-04 |
| UC-EXEC-05 | UC-15 | FR-SESSION-001..003, OS-01 | UC-EXEC-04 (MVS) |
| UC-EXEC-06 | UC-23 | FR-TASK-001 (Micro-stepping), FR-ADAPT-003 | UC-EXEC-05 |
| UC-EXEC-07 | UC-16 | FR-SESSION-003, OS-07 | UC-EXEC-06 |
| UC-EXEC-08 | UC-17 | FR-CALENDAR-002 | UC-EXEC-07 |
| UC-EXEC-09 | UC-17 | FR-AVAIL-003, FR-CALENDAR-002 | UC-EXEC-08 |
| UC-EXEC-10 | UC-18 | FR-CALENDAR-001..003, BUSR-08, OS-05 | UC-EXEC-09 |
| UC-EVAL-01 | UC-19 | FR-REPORT-001 | UC-ADAPT-01 |
| UC-EVAL-02 | UC-20 | FR-REPORT-003, Prove Mode v2 | UC-ADAPT-02 |
| UC-EVAL-03 | UC-20 | FR-REPORT-003 (Intelligent Revision), Prove Mode v2 | UC-ADAPT-02 (phần ôn) |
| UC-EVAL-04 | UC-21 | FR-REPORT-002, BUSR-12 | UC-ADAPT-03 |
| UC-EVAL-05 | — | Đề xuất v1.4 §3 (Review tháng) | — |
| UC-ADAPT-01 | UC-22 | FR-PAUSE-001, FR-PAUSE-002, BUSR-07 | UC-ADAPT-04 |
| UC-ADAPT-02 | UC-22 | FR-PAUSE-001, FR-PAUSE-002 | UC-ADAPT-05 |
| UC-ADAPT-03 | UC-23 | FR-ADAPT-001, FR-ADAPT-002, FR-ADAPT-003 | UC-ADAPT-06, UC-ADAPT-10 |
| UC-ADAPT-04 | UC-24 | FR-ADAPT-003 (Reset Ritual) | UC-ADAPT-07 |
| UC-ADAPT-05 | UC-25 | FR-ADAPT-001, BUSR-06 | UC-ADAPT-08 |
| UC-ADAPT-06 | UC-25 | FR-PROFILE-001 | UC-ADAPT-09 |
| UC-ADM-01 | UC-26 | FR-ADM-002, BUSR-11 | UC-ADM-01 |
| UC-ADM-02 | UC-26 | FR-ADM-002 | UC-ADM-02, UC-ADM-03 |
| UC-ADM-03 | UC-27 | FR-ADM-002 (đối soát) | UC-ADM-04 |
| UC-ADM-04 | UC-28 | FR-ADM-003 | UC-ADM-05 |
| UC-ADM-05 | — | Đề xuất `2026-12-admin-ai-provider-config.md` | — |
| UC-ADM-06 | — | Đề xuất `2026-12-admin-billing-catalog.md` | — |

**Mã cũ không còn là UC riêng** (lý do):

| Mã cũ | Xử lý trong v2 |
|---|---|
| UC-ADM-06 Xem nhật ký kiểm toán | Nhật ký kiểm toán là luồng log có cấu trúc (ADR-008), không có màn hình/API trong hệ thống → ràng buộc phi chức năng BUSR-11, không phải UC. |
| UC-ADM-07 Quản lý kho khái niệm tri thức | Không có API/UI quản trị; `learning_concepts` được sinh trong UC-PLAN-03 → bỏ. |
| UC-ACC-08 Dọn giữ chỗ/đơn treo | Business rule của UC-ACC-12 (N2). |
| UC-ADAPT-10 Đặt lại ngân sách dời lịch tuần | Business rule BR-ADAPT-03 trong UC-ADAPT-03 (N2). |
| UC-PLAN-08 Quản lý cột mốc | Chỉnh sửa cột mốc thuộc luồng duyệt của UC-PLAN-03. |

## 5. Mâu thuẫn tài liệu đã phát hiện (cần chủ sở hữu SRS xác nhận)

| # | Điểm lệch | Lựa chọn trong UML v2 | Tài liệu cần cập nhật |
|---|---|---|---|
| C1 | SRS FR-AUTH-004 mô tả **liên kết ký số** đặt lại mật khẩu; API thực tế dùng **mã OTP qua email** (`/password-reset/request-otp`, `/verify-otp`, `/confirm`). | Mô hình theo OTP (hành vi đang chạy), giữ thời hạn 15 phút và chống dò tài khoản. | SRS FR-AUTH-004. |
| C2 | SRS FR-AUTH-001 kích hoạt tài khoản ngay; API có bước **xác minh email bằng OTP** khi đăng ký. | UC-ACC-01 có bước xác minh OTP, actor phụ Dịch vụ email. | SRS FR-AUTH-001, §3.1 ACT-07. |
| C3 | Đổi mật khẩu, Thông báo trong ứng dụng chưa có FR. | UC-ACC-04, UC-ACC-08 đánh dấu `TODO(spec)`. | SRS §7.1. |
| C4 | Review tháng, Ôn tập REVISION_INSERT, Cấu hình nhà cung cấp AI mới ở dạng đề xuất. | Đưa vào UC-EVAL-05, UC-EVAL-03, UC-ADM-05. | SRS v1.4. |
| C6 | Code xóa tài khoản chấp nhận mật khẩu **hoặc** OTP qua email (tài khoản Google); SRS FR-PROFILE-002 chỉ nêu mật khẩu. | UC-ACC-09 có luồng 3a (OTP), actor phụ Dịch vụ email. | SRS FR-PROFILE-002. |
| C7 | Migration 0026 thêm `user_consents`, `audit_logs` (PDPL) nhưng SRS chưa có FR; `docs/database/schema.sql` chưa có 2 bảng này. | Thêm UC-ACC-13/14; ERD theo ORM (40 bảng). | SRS §7.15, `schema.sql` (sinh lại từ Alembic). |
| C5 | SRS §3.2 và §12 trỏ tới file UML cũ (`use-case-diagram.puml`, `class-diagram.puml`, 47 UC/5 phân hệ). | Không sửa SRS (AGENTS §8); thay link theo bảng trong `docs/uml/README.md`. | SRS §3.2 (NOTE), §12. |
