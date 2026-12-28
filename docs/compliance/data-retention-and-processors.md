# Chính sách lưu trữ dữ liệu (Retention TTL), Bên xử lý phụ & Liên hệ DPO

> **Trạng thái:** `[Bản nháp — chờ rà soát pháp lý]`
> **Ngày lập:** 2026-12-19

Tài liệu này tổng hợp thời hạn lưu trữ dự kiến/đồng bộ theo thiết kế của FocusFlow, danh sách bên xử lý dữ liệu (sub-processors) và mẫu thông tin liên hệ DPO.

---

## 1. Bảng thời hạn lưu trữ dữ liệu (Retention TTL)

| Bảng / Nhóm dữ liệu | Thời hạn lưu trữ (TTL) | Hành vi khi hết hạn / khi xóa tài khoản | Trạng thái kỹ thuật hiện tại |
|---|---|---|---|
| `notifications` | **90 ngày** | Tự động dọn các thông báo quá hạn | `TODO(impl)`: xác minh/bật Taskiq sweeper định kỳ theo TTL 90 ngày |
| `workflow_runs` (và `workflow_step_executions`) | **90 ngày** | Xóa các bản ghi chạy workflow đã hoàn tất/thất bại quá 90 ngày | `TODO(impl)`: xác minh/bật tác vụ dọn định kỳ |
| Raw clarification text (dữ liệu thô làm rõ mục tiêu) | **30 ngày** | Xóa nội dung văn bản thô sau 30 ngày (chỉ giữ cấu trúc kế hoạch đã chốt) | `TODO(impl)`: xác minh/bật cơ chế tẩy dữ liệu thô sau 30 ngày |
| `outbox_events` & `processed_events` (đã xử lý) | **30 ngày** | Xóa sự kiện đã phát hành/đã tiêu thụ quá 30 ngày để giữ gọn DB và hạn chế giữ PII dư thừa | `TODO(impl)`: xác minh/bật tác vụ dọn định kỳ |
| `ai_usage_logs` | **365 ngày** | Lưu phục vụ kiểm toán chi phí, hạn mức và truy vết kỹ thuật (không chứa prompt/PII thô) | `TODO(impl)`: xác minh/bật tác vụ dọn sau 365 ngày |
| `payment_transactions` (đã ẩn danh) | **Theo pháp luật thuế & kế toán Việt Nam** (`[Bản nháp — chờ rà soát pháp lý: xác minh thời hạn lưu chứng từ, thường 5–10 năm theo Luật Kế toán]`) | Khi người dùng xóa tài khoản (`POST /api/v1/account/delete`), giữ bản ghi giao dịch gắn với `user_id` đã ẩn danh hóa, không xóa chứng từ thanh toán | Đã triển khai trong `DeleteAccountUseCase` (chặn xóa nếu còn giao dịch đang chờ xử lý) |
| `users`, `learner_profiles`, `learner_memory_items`, `study_notes`, `roadmaps`, `study_sessions` | Trong thời gian tài khoản hoạt động | Ẩn danh hóa email (`deleted_<sha256>@anonymized.focusflow.local`), đổi `password_hash` ngẫu nhiên, xóa/dọn dữ liệu học tập và thu hồi token khi người dùng gọi `POST /api/v1/account/delete` | Đã triển khai trong `DeleteAccountUseCase` |
| Bản sao lưu PostgreSQL (`backups/postgres/`) | **7 ngày** (cục bộ trên VM staging) | Xoay vòng bản backup cũ theo [docs_ute/07_minh_chung/tai_lieu_pdf/staging-runbook.pdf](../../docs_ute/07_minh_chung/tai_lieu_pdf/staging-runbook.pdf) | Đã ghi nhận trong runbook; cần bản sao ngoài VM được mã hóa |

> **Lưu ý:** Toàn bộ các mốc TTL (`90d`, `30d`, `365d`) là chính sách mục tiêu của FocusFlow. Bộ phận pháp lý cần rà soát lại xem có cần rút ngắn hay kéo dài mốc nào theo **Luật 91/2025/QH15**, **Nghị định 356/2025/NĐ-CP** và **Luật Kế toán / Luật Quản lý thuế**.

---

## 2. Danh mục bên xử lý dữ liệu (Sub-processors)

| Nhà cung cấp | Vai trò | Khu vực / Quốc gia | Dữ liệu xử lý | Trạng thái hợp đồng DPA |
|---|---|---|---|---|
| **Microsoft Azure** | Hạ tầng VM, mạng, lưu trữ CSDL PostgreSQL & Redis | `eastasia` (Hong Kong) — theo [docs_ute/07_minh_chung/tai_lieu_pdf/staging-runbook.pdf](../../docs_ute/07_minh_chung/tai_lieu_pdf/staging-runbook.pdf) | Toàn bộ CSDL ứng dụng và log vận hành | `TODO(legal)` |
| **Google Cloud / Google LLC** (Gemini API, AI Studio, Google OAuth, Google Calendar) | LLM / Embedding, đăng nhập liên kết, đồng bộ lịch 2 chiều | Hoa Kỳ / toàn cầu | Văn bản đã che dấu PII (khi gọi LLM/embedding), email & sự kiện bận/rảnh (khi liên kết Calendar) | `TODO(legal)` |
| **OpenAI** | LLM (tùy chọn theo cấu hình admin) | Hoa Kỳ / toàn cầu | Văn bản đã che dấu PII + tóm tắt hồ sơ học tập | `TODO(legal)` |
| **Anthropic** | LLM (tùy chọn theo cấu hình admin) | Hoa Kỳ / toàn cầu | Văn bản đã che dấu PII + tóm tắt hồ sơ học tập | `TODO(legal)` |
| **PayOS** | Cổng thanh toán / xác nhận giao dịch webhook | Việt Nam | Thông tin đơn hàng, mã giao dịch, số tiền, trạng thái thanh toán (chỉ bật khi `PAID_ENABLED`) | `TODO(legal)` |
| **Nhà cung cấp SMTP / Email** | Gửi mã OTP đăng ký, đặt lại mật khẩu, email thông báo | `TODO(ops): ghi rõ nhà cung cấp production (ví dụ: Resend / SES / Google Workspace)` | Địa chỉ email người nhận và nội dung thông báo hệ thống | `TODO(legal)` |

> **Ghi chú:** Khi triển khai **PayOS** hoặc nhà cung cấp SMTP ở production, cần cập nhật lại cột *Khu vực / Quốc gia* và ký DPA / phụ lục bảo vệ dữ liệu cá nhân tương ứng. Nếu bổ sung thêm bất kỳ sub-processor nước ngoài nào, phải cập nhật [ctia-cross-border-template-form-10.md](./ctia-cross-border-template-form-10.md).

---

## 3. Mẫu thông tin liên hệ DPO (Data Protection Officer)

```text
Đơn vị vận hành (Bên kiểm soát dữ liệu cá nhân):
  TODO(legal): Tên đơn vị vận hành
  Địa chỉ: TODO(legal): Địa chỉ trụ sở đăng ký
  Mã số thuế / ĐKDN: TODO(legal): MST / ĐKDN

Bộ phận / Nhân sự phụ trách bảo vệ dữ liệu cá nhân (DPO):
  Họ tên / Chức danh: TODO(legal): Họ tên DPO
  Email liên hệ quyền riêng tư & sự cố: privacy@focusflow.example
  Số điện thoại liên hệ: TODO(legal): Số điện thoại DPO
  Kênh tiếp nhận yêu cầu của chủ thể dữ liệu:
    - Xuất dữ liệu tự phục vụ: Cài đặt tài khoản -> Xuất dữ liệu (GET /api/v1/account/export)
    - Xóa tài khoản tự phục vụ: Cài đặt tài khoản -> Xóa tài khoản (POST /api/v1/account/delete)
    - Yêu cầu khác / khiếu nại: gửi email tới privacy@focusflow.example
```
