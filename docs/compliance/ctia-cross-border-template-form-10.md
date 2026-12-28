# Bản nháp CTIA — Hồ sơ đánh giá tác động chuyển dữ liệu cá nhân ra nước ngoài (Mẫu 10)

> **Trạng thái:** `[Bản nháp — chờ rà soát pháp lý]`
> **Cơ quan tiếp nhận dự kiến:** Cục An ninh mạng và phòng, chống tội phạm sử dụng công nghệ cao (**A05 — Bộ Công an**)
> **Mẫu tham chiếu:** Mẫu 10 — Nghị định 356/2025/NĐ-CP hướng dẫn Luật 91/2025/QH15 `[Bản nháp — chờ rà soát pháp lý: đối chiếu biểu mẫu chính thức và thời hạn nộp trên Công báo]`
> **Ngày lập:** 2026-12-19

---

## 1. Thông tin Bên chuyển dữ liệu (tại Việt Nam)

| Trường | Giá trị |
|---|---|
| Tên tổ chức / đơn vị vận hành | `TODO(legal): Tên đơn vị vận hành` |
| Mã số thuế / ĐKDN | `TODO(legal): MST / số ĐKDN` |
| Địa chỉ trụ sở | `TODO(legal): Địa chỉ tại Việt Nam` |
| Đầu mối liên hệ / DPO | `TODO(legal): Họ tên` — `privacy@focusflow.example` |
| Hệ thống phát sinh chuyển dữ liệu | FocusFlow (Web App & Backend API/Worker) |

---

## 2. Danh mục luồng chuyển dữ liệu cá nhân ra nước ngoài

### 2.1. Hạ tầng lưu trữ đám mây (Hosting & Database)

- **Nhà cung cấp:** Microsoft Azure
- **Khu vực (Region):** **`eastasia` (Hong Kong)** — tham chiếu thực tế triển khai staging tại [docs_ute/07_minh_chung/tai_lieu_pdf/staging-runbook.pdf](../../docs_ute/07_minh_chung/tai_lieu_pdf/staging-runbook.pdf) (VM `Standard_B2als_v2`, domain `focusflow.coftech.dev`).
- **Thành phần lưu trữ trên VM:** PostgreSQL 16 (`pgvector`), Redis 7 (AOF), ứng dụng backend/frontend (Docker Compose), bản sao lưu `pg_dump` cục bộ (giữ 7 ngày).
- **Loại dữ liệu:** Toàn bộ CSDL ứng dụng (tài khoản, hồ sơ học tập, lộ trình, lịch học, ghi chú, giao dịch thanh toán, log vận hành).
- **Mục đích:** Vận hành hạ tầng dịch vụ FocusFlow.

### 2.2. Nhà cung cấp mô hình ngôn ngữ lớn (LLM) & Embedding

- **Nhà cung cấp có thể cấu hình qua Shared AI Harness (`LLMProviderPort` / `provider_config`):**
  - **Google Gemini** (LLM / Google AI Studio Embeddings)
  - **OpenAI** (tùy chọn qua cổng cấu hình AI)
  - **Anthropic** (tùy chọn qua cổng cấu hình AI)
  - *(Lưu ý staging theo runbook: hiện có thể đi qua gateway HTTPS cấu hình tại `LLM_BASE_URL` và embedding tự host `google/embeddinggemma-300m` — cần rà soát cụ thể đường đi mạng trước khi nộp hồ sơ chính thức.)*
- **Loại dữ liệu gửi đi:**
  - **Được phép gửi:** Văn bản câu hỏi/mục tiêu học đã qua bước che dấu PII (`mask_pii_and_secrets()`), tóm tắt hồ sơ học tập (`learner_profile` summary) cần thiết để sinh lộ trình/lịch/chấm minh chứng, và đoạn trích RAG đã cô lập trong thẻ `<untrusted_knowledge_context>`.
  - **Bị chặn ở tầng `ContextEngine`:** Ghi chú thô (`study_notes`) và lịch sử phiên học thô (`study_sessions`) không được gửi nguyên trạng ra ngoài; không gửi `password_hash`, JWT, refresh token hay OAuth token.
- **Mục đích:** Sinh lộ trình học, tối ưu kế hoạch học tập, hỗ trợ làm rõ mục tiêu và chấm điểm minh chứng (Prove Mode).

### 2.3. Tích hợp xác thực và lịch bên thứ ba (Google OAuth & Calendar)

- **Nhà cung cấp:** Google LLC (Google Identity / Google Calendar API).
- **Cấu hình thực tế:** `CALENDAR_PROVIDER=google`, callback `https://<domain>/api/v1/account/calendar/google/callback` (theo [docs_ute/07_minh_chung/tai_lieu_pdf/staging-runbook.pdf](../../docs_ute/07_minh_chung/tai_lieu_pdf/staging-runbook.pdf)).
- **Loại dữ liệu trao đổi:** Mã ủy quyền OAuth, địa chỉ email tài khoản Google liên kết, sự kiện khung giờ bận/rảnh để đồng bộ lịch học. Token làm mới được mã hóa **Fernet** khi lưu trong CSDL FocusFlow.
- **Mục đích:** Đăng nhập liên kết (SSO) và đồng bộ hai chiều lịch học theo yêu cầu chủ động của người dùng.

---

## 3. Đánh giá rủi ro và biện pháp giảm thiểu

| Rủi ro | Biện pháp giảm thiểu hiện có | Hạng mục cần bổ sung (`TODO`) |
|---|---|---|
| Lộ PII hoặc bí mật trong prompt gửi LLM | `mask_pii_and_secrets()` tại `untrusted_context.py` / `prompt_sanitizer.py`; chặn ghi chú/phiên thô ở `ContextEngine` | Kiểm thử hồi quy tự động xác minh không rò rỉ email/SĐT/token vào payload LLM |
| Prompt injection từ tài liệu RAG | Đóng gói bắt buộc trong thẻ `<untrusted_knowledge_context>` và kiểm soát SSRF khi nạp URL | Đảm bảo người dùng nhận thông báo khi tài liệu tải lên được nhúng qua API ngoài (nếu bật) |
| Truy cập trái phép trên hạ tầng Azure `eastasia` | HTTPS qua Caddy/Cloudflare, khóa SSH pin host key, `.env` quyền `600`, password DB/Redis riêng cho từng môi trường | Bật Cloudflare Proxied + mã hóa bản sao lưu ngoài VM (`TODO(ops)`) |
| Nhà cung cấp AI dùng dữ liệu người dùng để huấn luyện mô hình | Sử dụng API tier thương mại/enterprise không dùng dữ liệu để train (cần xác nhận trong từng hợp đồng DPA) | `TODO(legal)` xác nhận điều khoản opt-out training với Google, OpenAI, Anthropic |

---

## 4. Checklist hợp đồng DPA & Bên xử lý phụ (Sub-processors)

| Bên nhận dữ liệu | Vai trò | DPA / Điều khoản bảo vệ dữ liệu cần hoàn tất | Trạng thái |
|---|---|---|---|
| **Microsoft Azure** (`eastasia`) | Hạ tầng máy chủ & lưu trữ | Microsoft Data Protection Addendum (DPA), điều khoản khu vực lưu trữ dữ liệu | `TODO(legal)` |
| **Google Cloud / Google LLC** (Gemini API, AI Studio, OAuth, Calendar) | AI/Embedding & xác thực/đồng bộ lịch | Google Cloud Data Processing Addendum; xác nhận API tier không dùng prompt để train | `TODO(legal)` |
| **OpenAI** | LLM (tùy chọn) | OpenAI Data Processing Addendum / chính sách zero-retention & không train | `TODO(legal)` |
| **Anthropic** | LLM (tùy chọn) | Anthropic Data Processing Addendum / chính sách không train dữ liệu API | `TODO(legal)` |
| **Gateway LLM trung gian** (nếu sử dụng trong staging/prod) | Proxy API LLM | Xác minh tư cách pháp lý, vị trí máy chủ, nhật ký truy cập và hợp đồng DPA | `TODO(legal)` |

---

## 5. Hồ sơ nộp A05 & theo dõi thay đổi

- **Thời hạn nộp hồ sơ CTIA:** `[Bản nháp — chờ rà soát pháp lý: xác minh số ngày theo Luật 91/2025/QH15 & Nghị định 356/2025/NĐ-CP kể từ ngày bắt đầu chuyển dữ liệu ra nước ngoài]`.
- **Cập nhật khi thay đổi:** Mọi thay đổi về vùng máy chủ (region), bổ sung nhà cung cấp AI mới, hoặc thay đổi loại dữ liệu gửi ra nước ngoài đều phải cập nhật lại Mẫu 10 này và thông báo cho A05 theo thời hạn pháp luật quy định.
- **Lựa chọn dài hạn (nếu cần lưu trữ tại Việt Nam):** Cân nhắc di chuyển hoặc sao lưu DB chính về vùng hạ tầng tại Việt Nam nếu khách hàng doanh nghiệp/giáo dục yêu cầu data residency nội địa.
