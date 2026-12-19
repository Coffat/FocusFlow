# Hồ sơ tuân thủ bảo vệ dữ liệu cá nhân (PDPL) — FocusFlow

> **Trạng thái:** `[Bản nháp — chờ rà soát pháp lý]`
> **Ngày lập:** 2026-12-19
> **Đơn vị vận hành (Data Controller):** `TODO(legal): Tên đơn vị vận hành`
> **Đầu mối bảo vệ dữ liệu (DPO):** `TODO(legal): Họ tên / bộ phận phụ trách` — `privacy@focusflow.example`

Tài liệu này là mục lục và bản tóm tắt hiện trạng tuân thủ pháp luật Việt Nam về bảo vệ dữ liệu cá nhân (**PDPL**) cho hệ thống **FocusFlow** (*adaptive AI-powered learning management system*). Toàn bộ các mốc thời gian, số điều khoản và mẫu biểu chưa được đối chiếu trực tiếp với Công báo đều được gắn nhãn `[Bản nháp — chờ rà soát pháp lý]`.

---

## 1. Danh mục tài liệu trong thư mục

| Tài liệu | Mục đích | Trạng thái |
|---|---|---|
| [README.md](./README.md) | Mục lục, ánh xạ khung pháp lý, đối chiếu kỹ thuật vs. pháp lý và câu hỏi mở | Bản nháp |
| [dpia-template-form-09.md](./dpia-template-form-09.md) | Bản nháp Hồ sơ đánh giá tác động xử lý dữ liệu cá nhân (**DPIA — Mẫu 09**) | `[Bản nháp — chờ rà soát pháp lý]` |
| [ctia-cross-border-template-form-10.md](./ctia-cross-border-template-form-10.md) | Bản nháp Hồ sơ đánh giá tác động chuyển dữ liệu cá nhân ra nước ngoài (**CTIA — Mẫu 10**) nộp A05 | `[Bản nháp — chờ rà soát pháp lý]` |
| [breach-response-sop.md](./breach-response-sop.md) | Quy trình ứng phó sự cố và thông báo vi phạm dữ liệu cá nhân | `[Bản nháp — chờ rà soát pháp lý]` |
| [data-retention-and-processors.md](./data-retention-and-processors.md) | Bảng thời hạn lưu trữ (TTL), danh mục bên xử lý dữ liệu (sub-processors) và mẫu liên hệ DPO | `[Bản nháp — chờ rà soát pháp lý]` |

---

## 2. Ánh xạ khung pháp lý Việt Nam

> [!IMPORTANT]
> Mọi số điều, thời hạn và mức phạt dưới đây cần được bộ phận pháp lý đối chiếu với bản chính thức đăng trên Công báo trước khi nộp hồ sơ cho cơ quan có thẩm quyền (`[Bản nháp — chờ rà soát pháp lý]`).

| Văn bản pháp lý | Hiệu lực / Vai trò | Liên quan chính tới FocusFlow |
|---|---|---|
| **Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15** | Hiệu lực từ **01/01/2026** `[Bản nháp — chờ rà soát pháp lý]` | Nguyên tắc xử lý, quyền của chủ thể dữ liệu (đồng ý, truy cập/xuất, chỉnh sửa, xóa), nghĩa vụ lập DPIA và CTIA, thông báo vi phạm dữ liệu. |
| **Nghị định 356/2025/NĐ-CP** (thay thế Nghị định 13/2023/NĐ-CP) | Hướng dẫn thi hành Luật 91/2025/QH15 `[Bản nháp — chờ rà soát pháp lý]` | Phân loại dữ liệu cá nhân cơ bản / nhạy cảm, mẫu biểu DPIA (Mẫu 09) & CTIA (Mẫu 10), quy tắc miễn trừ cho startup/DN nhỏ & vừa (ví dụ: rà soát Điều 41 — miễn trừ 5 năm có áp dụng khi xử lý dữ liệu nhạy cảm hay không). |
| **Nghị định 330** (xử phạt vi phạm hành chính về bảo vệ dữ liệu cá nhân) | Chế tài hành chính `[Bản nháp — chờ rà soát pháp lý: xác minh số hiệu đầy đủ & ngày hiệu lực trên Công báo]` | Rủi ro xử phạt khi thiếu DPIA/CTIA, chậm thông báo sự cố vi phạm dữ liệu, chuyển dữ liệu ra nước ngoài không hợp lệ hoặc không thực hiện quyền xóa/xuất dữ liệu của người dùng. |
| **Pháp luật thuế và kế toán Việt Nam** | Hiện hành | Yêu cầu lưu trữ chứng từ giao dịch thanh toán (`payment_transactions` đã ẩn danh sau khi người dùng xóa tài khoản). |

> **Lưu ý về thuật ngữ:** Một số tài liệu kiểm toán cũ trong `docs/audits/` và đặc tả `FR-PROFILE-002` dùng thuật ngữ "GDPR Điều 17 / Điều 20". Khi vận hành tại Việt Nam, căn cứ pháp lý chính là **Luật 91/2025/QH15 và Nghị định 356/2025/NĐ-CP**; các cơ chế kỹ thuật xuất/xóa dữ liệu tương ứng vẫn được duy trì.

---

## 3. Hiện trạng: Đã triển khai kỹ thuật vs. Cần pháp lý / vận hành phê duyệt

### 3.1. Đã triển khai về mặt kỹ thuật (có bằng chứng trong repo)

| Hạng mục | Bằng chứng trong mã nguồn |
|---|---|
| Băm mật khẩu bằng **Argon2id** (`pwdlib[argon2]`) | `backend/src/account/domain/services/password_hasher.py`, `backend/src/shared_kernel/config.py` |
| Phiên đăng nhập **JWT HttpOnly cookie** (không lưu token trong `localStorage`) | `backend/src/shared_kernel/config.py`, `frontend/` (`withCredentials`) |
| Mã hóa token OAuth Google Calendar bằng **Fernet** | `backend/src/shared_kernel/infrastructure/security/encryption.py` |
| Băm token WebCal bằng **SHA-256** | `backend/src/account/` (`webcal_tokens`) |
| Che dấu PII & secret trước khi gửi LLM (`mask_pii_and_secrets`) | `backend/src/shared_kernel/application/harness/untrusted_context.py`, `backend/src/shared_kernel/infrastructure/external_ai/prompt_sanitizer.py` |
| Cô lập dữ liệu RAG trong thẻ `<untrusted_knowledge_context>` | `backend/src/shared_kernel/application/harness/untrusted_context.py`, `backend/src/planning/application/services/roadmap_context_builder.py` |
| **Xuất dữ liệu cá nhân** (`GET /api/v1/account/export`) | Đã kiểm chứng E2E; loại bỏ `password_hash`, token mã hóa và bí mật |
| **Xóa & ẩn danh hóa tài khoản** (`POST /api/v1/account/delete`, `FR-PROFILE-002`) | `backend/src/account/application/use_cases/profile/delete_account_use_case.py` (xác nhận mật khẩu, chặn admin tự xóa, chặn khi còn giao dịch chờ, ẩn danh email `deleted_<sha256>@anonymized.focusflow.local`, đổi hash mật khẩu ngẫu nhiên, phát `AccountDeletedEvent` qua outbox, thu hồi refresh token) |
| Công tắc bộ nhớ AI (`learner_memory_enabled`) | `backend/src/shared_kernel/config.py` (cờ cấu hình cấp hệ thống; cần đối chiếu khi mở công tắc per-user nếu chưa có trên UI/DB) |

### 3.2. Chưa có / Cần triển khai thêm về kỹ thuật (`TODO(impl)`)

- Bảng lưu trữ bằng chứng đồng ý (`user_consents`) và bảng nhật ký kiểm toán truy cập/thay đổi dữ liệu (`audit_logs`) **chưa có** trong migration hiện tại của repo (head hiện tại trên đĩa là `0025_billing_plan_catalog`, tổng 38 bảng ứng dụng).
- Tác vụ tự động dọn dẹp dữ liệu theo đúng bảng TTL lưu trữ (ví dụ: `notifications` 90 ngày, `workflow_runs` 90 ngày, raw clarification text 30 ngày, `outbox_events`/`processed_events` đã xử lý 30 ngày, `ai_usage_logs` 365 ngày) cần được đối chiếu và bật lịch chạy định kỳ.
- Kiểm tra công tắc **per-user** cho AI memory toggle và che dấu PII trong giao diện admin (cùng log audit admin) trước khi go-live production.

### 3.3. Cần pháp lý & vận hành ký duyệt (`TODO(legal)`)

- Xác định tư cách pháp lý đầy đủ của đơn vị vận hành (Data Controller), chỉ định **DPO** chính thức và công bố thông tin liên hệ.
- Đối chiếu toàn bộ số điều, thời hạn và mẫu biểu trong bộ tài liệu này với bản Công báo chính thức của Luật 91/2025/QH15, Nghị định 356/2025/NĐ-CP và Nghị định 330.
- Ký kết **DPA (Data Processing Agreement)** với các sub-processor ngoài lãnh thổ Việt Nam (Azure, Google, OpenAI, Anthropic) và hoàn thiện hồ sơ nộp **A05 (Cục An ninh mạng và phòng, chống tội phạm sử dụng công nghệ cao)**.
- Công bố Chính sách bảo mật (Privacy Policy) và Điều khoản sử dụng bằng tiếng Việt khớp với thực tế xử lý dữ liệu của FocusFlow.

---

## 4. Câu hỏi mở cần pháp lý xác nhận

1. **Hồ sơ hành vi học tập có được coi là dữ liệu cá nhân nhạy cảm?**
   Các bảng `learner_profiles`, `learner_memory_items`, `learner_concept_masteries`, `study_sessions` và `study_notes` phản ánh thói quen, mức độ tập trung, lỗi sai và tiến độ học tập. Cần pháp lý kết luận liệu tập dữ liệu này có thuộc nhóm **dữ liệu cá nhân nhạy cảm** theo Nghị định 356/2025/NĐ-CP hay không — vì điều này quyết định việc startup có được áp dụng miễn trừ 5 năm (rà soát Điều 41) hay **bắt buộc** lập và nộp DPIA/CTIA ngay.
2. **Thời hạn SLA theo Công báo:**
   Cần xác nhận chính xác số ngày/giờ theo quy định chính thức cho:
   - Thông báo sự cố vi phạm dữ liệu tới **A05** (Nghị định 13/2023 trước đây quy định **72 giờ**; cần xác minh Luật 91/2025 & Nghị định 356/2025 có thay đổi hay không).
   - Thời hạn phản hồi yêu cầu truy cập/xuất/chỉnh sửa/xóa dữ liệu của chủ thể dữ liệu.
   - Thời hạn nộp hồ sơ DPIA (Mẫu 09) và CTIA (Mẫu 10) kể từ khi bắt đầu xử lý/chuyển dữ liệu ra nước ngoài.
3. **Số hiệu và mức phạt của Nghị định 330:**
   Cần điền chính xác số hiệu đầy đủ (ví dụ: `330/2025/NĐ-CP` hoặc số hiệu ban hành thực tế), ngày hiệu lực và khung phạt áp dụng cho hành vi vi phạm nghĩa vụ DPIA/CTIA/thông báo sự cố.
