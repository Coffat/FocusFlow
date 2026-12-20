# Bản nháp DPIA — Hồ sơ đánh giá tác động xử lý dữ liệu cá nhân (Mẫu 09)

> **Trạng thái:** `[Bản nháp — chờ rà soát pháp lý]`
> **Mẫu tham chiếu:** Mẫu 09 — Nghị định 356/2025/NĐ-CP hướng dẫn Luật 91/2025/QH15 `[Bản nháp — chờ rà soát pháp lý: đối chiếu biểu mẫu chính thức trên Công báo]`
> **Ngày lập:** 2026-12-19

---

## 1. Thông tin Bên kiểm soát dữ liệu cá nhân

| Trường | Giá trị |
|---|---|
| Tên tổ chức / đơn vị vận hành | `TODO(legal): Tên đơn vị vận hành` |
| Mã số thuế / Giấy chứng nhận ĐKDN | `TODO(legal): MST / số ĐKDN` |
| Địa chỉ trụ sở | `TODO(legal): Địa chỉ đăng ký kinh doanh` |
| Người đại diện theo pháp luật | `TODO(legal): Họ tên, chức vụ` |
| Bộ phận / Nhân sự phụ trách bảo vệ dữ liệu (DPO) | `TODO(legal): Họ tên / phòng ban` |
| Email liên hệ DPO | `privacy@focusflow.example` (`TODO(legal): thay bằng email chính thức`) |
| Hệ thống áp dụng | FocusFlow (Web App Angular 21+ & Backend FastAPI/PostgreSQL 16) |

---

## 2. Danh mục dữ liệu cá nhân xử lý

Ánh xạ theo schema thực tế của FocusFlow (migration head `0025_billing_plan_catalog`, 38 bảng ứng dụng):

| Nhóm dữ liệu | Bảng chính | Trường / Nội dung tiêu biểu | Phân loại sơ bộ |
|---|---|---|---|
| **Tài khoản & định danh** | `users` | `email`, `full_name`, `password_hash` (Argon2id), `role`, `status`, thông tin đăng nhập SSO | Cơ bản |
| **Lịch rảnh & tích hợp lịch** | `availabilities`, `availability_slots`, `calendar_connections`, `webcal_tokens` | Khung giờ học rảnh, token OAuth mã hóa Fernet, hash SHA-256 token WebCal | Cơ bản |
| **Hồ sơ học tập & bộ nhớ AI** | `learner_profiles`, `learner_memory_items`, `learner_concept_masteries` | Phong cách/nhịp độ học, mục tiêu, ghi nhớ cá nhân hóa AI, mức độ thành thạo khái niệm | **Cần đánh giá nhạy cảm** (hồ sơ hành vi học tập) |
| **Kế hoạch học tập & tài liệu RAG** | `goals`, `roadmaps`, `milestones`, `tasks`, `schedule_proposals`, `official_schedules`, `schedule_blocks`, `knowledge_sources`, `knowledge_chunks` | Mục tiêu học, lộ trình, nhiệm vụ, lịch học, nội dung tài liệu người dùng tải lên | Cơ bản (có thể chứa dữ liệu người dùng tự nhập trong tài liệu RAG) |
| **Thực thi phiên học & ghi chú** | `study_sessions`, `session_tasks`, `pause_records`, `study_notes`, `schedule_change_logs` | Thời lượng tập trung, lịch sử tạm dừng, ghi chú học tập tự do | **Cần đánh giá nhạy cảm** (nội dung tự do `study_notes`) |
| **Đánh giá & minh chứng** | `ai_reviews`, `milestone_proofs` | Bài nộp minh chứng học tập, nhận xét/đánh giá từ AI | Cơ bản / **Cần đánh giá nhạy cảm** |
| **Thanh toán & gói dịch vụ** | `payment_transactions`, `billing_plan_versions` | Mã giao dịch, trạng thái, số tiền, snapshot gói dịch vụ (không lưu trực tiếp số thẻ) | Cơ bản / Tài chính |
| **Hạn mức AI & vận hành hệ thống** | `ai_quotas`, `ai_quota_reservations`, `ai_usage_logs`, `notifications`, `workflow_runs`, `workflow_step_executions`, `outbox_events`, `processed_events` | Lượt gọi AI, chi phí token, thông báo người dùng, lịch sử chạy workflow | Kỹ thuật / Nhật ký xử lý |

> **Ghi chú:** Các bảng `user_consents` và `audit_logs` hiện **chưa có** trong migration head `0025_billing_plan_catalog` (`TODO(impl)`). Khi bổ sung, cần cập nhật lại mục 2 của hồ sơ này.

---

## 3. Mục đích xử lý và cơ sở pháp lý

| Mục đích xử lý | Dữ liệu liên quan | Cơ sở pháp lý / Sự đồng ý |
|---|---|---|
| Tạo tài khoản, xác thực đăng nhập, đặt lại mật khẩu qua OTP email | `users` | Thực hiện hợp đồng / dịch vụ người dùng yêu cầu; sự đồng ý khi đăng ký |
| Sinh lộ trình học cá nhân hóa (`Roadmap`) và tối ưu lịch học (`Schedule`) | `goals`, `roadmaps`, `availabilities`, `learner_profiles`, `learner_memory_items` | Sự đồng ý rõ ràng của người học khi sử dụng tính năng AI |
| Phân tích RAG từ tài liệu người dùng cung cấp | `knowledge_sources`, `knowledge_chunks` | Sự đồng ý của người học khi chủ động tải lên tài liệu / nhập URL |
| Đồng bộ hai chiều Google Calendar & phát WebCal (`.ics`) | `calendar_connections`, `webcal_tokens`, `schedule_blocks` | Sự đồng ý rõ ràng qua Google OAuth consent / hành động bật WebCal |
| Ghi nhận phiên học, chấm minh chứng (Prove Mode), tổng hợp tiến độ | `study_sessions`, `study_notes`, `milestone_proofs`, `ai_reviews` | Thực hiện tính năng cốt lõi theo yêu cầu của người học |
| Xử lý thanh toán, nâng cấp gói và xuất/lưu chứng từ kế toán | `payment_transactions` | Thực hiện giao dịch & nghĩa vụ theo pháp luật thuế/kế toán |
| Bảo mật, chống lạm dụng, kiểm soát hạn mức AI và thông báo | `ai_quotas`, `ai_usage_logs`, `notifications` | Nghĩa vụ bảo đảm an ninh hệ thống & vận hành dịch vụ |

---

## 4. Đánh giá rủi ro dữ liệu nhạy cảm & Miễn trừ startup 5 năm

> [!WARNING]
> **`[Bản nháp — chờ rà soát pháp lý]`** Theo dự thảo/hướng dẫn liên quan đến **Điều 41 Nghị định 356/2025/NĐ-CP**, một số doanh nghiệp nhỏ/startup có thể được xem xét miễn trừ một số nghĩa vụ trong **5 năm**. Tuy nhiên, miễn trừ này **thường KHÔNG áp dụng** (hoặc bị hạn chế nghiêm ngặt) khi doanh nghiệp **xử lý dữ liệu cá nhân nhạy cảm** hoặc cung cấp dịch vụ có quy mô lớn/rủi ro cao.

**Rủi ro cần đánh giá đối với FocusFlow:**

1. **Rủi ro phân loại `learner_profiles`, `learner_memory_items`, `learner_concept_masteries`:**
   Hệ thống suy luận điểm mạnh, điểm yếu, nhịp độ tập trung và thói quen học tập xuyên suốt nhiều lộ trình. Nếu cơ quan quản lý coi đây là hồ sơ hành vi/đánh giá cá nhân thuộc diện nhạy cảm, FocusFlow **không được dựa vào miễn trừ 5 năm** và phải nộp DPIA (Mẫu 09) đầy đủ.
2. **Rủi ro nội dung tự do (`study_notes`, tài liệu RAG):**
   Người học có thể tự nhập thông tin nhạy cảm ngoài ý muốn vào ghi chú hoặc tài liệu tải lên.
3. **Rủi ro chuyển dữ liệu ra nước ngoài:**
   FocusFlow sử dụng Azure region `eastasia` (Hong Kong) và các nhà cung cấp LLM/OAuth quốc tế (xem [ctia-cross-border-template-form-10.md](./ctia-cross-border-template-form-10.md)), làm phát sinh nghĩa vụ lập CTIA (Mẫu 10) độc lập với câu hỏi miễn trừ.
4. **Rủi ro vị thành niên / người học dưới độ tuổi trưởng thành:**
   Cần `TODO(legal)` xác định điều khoản độ tuổi sử dụng (ví dụ ≥ 16 tuổi hoặc cần sự đồng ý của phụ huynh/người giám hộ theo Luật 91/2025/QH15).

**Khuyến nghị:** Chủ động hoàn thiện và duy trì DPIA/CTIA đầy đủ như trường hợp **không áp dụng miễn trừ**, để loại bỏ rủi ro chế tài theo Nghị định 330.

---

## 5. Biện pháp bảo vệ kỹ thuật và tổ chức

| Biện pháp | Trạng thái | Ghi chú triển khai |
|---|---|---|
| Băm mật khẩu **Argon2id** | Đã triển khai | Sử dụng `pwdlib[argon2]` |
| Cookie **JWT HttpOnly** (không lưu token trong JS/`localStorage`) | Đã triển khai | Kèm `withCredentials`, xoay vòng refresh token (RTR) |
| Mã hóa **Fernet** cho OAuth refresh token Google Calendar | Đã triển khai | `backend/src/shared_kernel/infrastructure/security/encryption.py` |
| Băm **SHA-256** cho WebCal token | Đã triển khai | Không lưu token thô trong CSDL |
| **Che dấu PII & secret trước khi gửi LLM** | Đã triển khai | `mask_pii_and_secrets()` trong `untrusted_context.py` & `prompt_sanitizer.py` |
| **Cô lập RAG trong thẻ `<untrusted_knowledge_context>`** | Đã triển khai | Ngăn prompt injection và tách biệt ngữ cảnh người dùng |
| **Che dấu PII trong log hệ thống (log redaction)** | Cần xác minh phạm vi phủ toàn bộ logger (`TODO(impl)`) | Đảm bảo không ghi email, mật khẩu, token, ghi chú thô vào log |
| **Công tắc AI memory (per-user toggle)** | Hệ thống có cờ `learner_memory_enabled`; **cần kiểm chứng/bổ sung công tắc riêng theo từng người dùng trên UI/DB** (`TODO(impl)`) | Cho phép người dùng tắt ghi nhớ AI cá nhân hóa |
| **Che dấu PII trên trang quản trị (Admin) + nhật ký audit** | Cần xác minh / bổ sung bảng `audit_logs` (`TODO(impl)`) | Đảm bảo admin chỉ xem dữ liệu cần thiết và mọi thao tác nhạy cảm đều có vết |
| **Chặn IDOR theo `user_id`** | Đã triển khai theo nguyên tắc kiến trúc | Tài nguyên không thuộc user trả về HTTP 404 |
| **Quyền xuất & xóa dữ liệu cá nhân** | Đã triển khai | `GET /api/v1/account/export` và `POST /api/v1/account/delete` (ẩn danh PII, giữ giao dịch đã ẩn danh cho mục đích kế toán) |

---

## 6. Quyền của chủ thể dữ liệu và cách thực thi

- **Quyền được biết / Đồng ý:** Cung cấp thông báo quyền riêng tư và xin xác nhận đồng ý trước khi thu thập/xử lý (`TODO(legal)` hoàn thiện nội dung hiển thị; `TODO(impl)` lưu bằng chứng `user_consents`).
- **Quyền truy cập / Xuất dữ liệu:** Người học tự tải bản xuất JSON qua `GET /api/v1/account/export`.
- **Quyền chỉnh sửa:** Cập nhật hồ sơ, mục tiêu và tùy chọn trong `/settings`.
- **Quyền xóa / Ẩn danh hóa:** Gọi `POST /api/v1/account/delete` (yêu cầu xác nhận mật khẩu; không xóa giao dịch thanh toán đã ẩn danh phục vụ nghĩa vụ thuế/kế toán).
- **Thời hạn phản hồi yêu cầu thủ công qua DPO:** `[Bản nháp — chờ rà soát pháp lý: xác minh số ngày theo Luật 91/2025/QH15 & Nghị định 356/2025/NĐ-CP trên Công báo]`.

---

## 7. Phê duyệt hồ sơ

| Vai trò | Họ tên | Chữ ký / Ngày |
|---|---|---|
| Đại diện đơn vị vận hành | `TODO(legal)` | `____/____/______` |
| Phụ trách bảo vệ dữ liệu (DPO) | `TODO(legal)` | `____/____/______` |
| Phụ trách kỹ thuật | `TODO(ops)` | `____/____/______` |
