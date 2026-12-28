# Quy trình ứng phó sự cố và vi phạm dữ liệu cá nhân (Breach Response SOP)

> **Trạng thái:** `[Bản nháp — chờ rà soát pháp lý]`
> **Khung pháp lý tham chiếu:** Luật 91/2025/QH15, Nghị định 356/2025/NĐ-CP (thay thế Nghị định 13/2023/NĐ-CP), Nghị định 330 `[Bản nháp — chờ rà soát pháp lý: đối chiếu thời hạn thông báo chính thức trên Công báo]`
> **Ngày lập:** 2026-12-19

---

## 1. Mục đích và phạm vi

Quy trình này hướng dẫn đội ngũ kỹ thuật, vận hành và pháp lý của FocusFlow phát hiện, cô lập, đánh giá mức độ nghiêm trọng, thông báo nội bộ, báo cáo cơ quan quản lý (**A05**) và thông báo cho người dùng khi xảy ra sự cố an ninh hoặc vi phạm dữ liệu cá nhân (personal data breach).

Áp dụng cho mọi môi trường xử lý dữ liệu người dùng thật (production và staging có dữ liệu thật), bao gồm máy chủ Azure `eastasia`, CSDL PostgreSQL 16, Redis 7, dịch vụ backend/frontend và các tích hợp bên thứ ba (Google OAuth/Calendar, LLM providers, SMTP, PayOS).

---

## 2. Phân loại mức độ nghiêm trọng (Severity Triage)

| Mức | Mô tả | Ví dụ tại FocusFlow | Thời gian phản hồi nội bộ (mục tiêu) |
|---|---|---|---|
| **P1 — Nghiêm trọng (Critical)** | Nghi ngờ hoặc xác nhận rò rỉ/sửa đổi/mất dữ liệu cá nhân nhạy cảm, khóa bí mật hoặc diện rộng | Lộ `SECRET_KEY`/`FERNET_KEY`, dump CSDL `users`/`payment_transactions`, lộ token OAuth, lỗi IDOR diện rộng | **≤ 30 phút** |
| **P2 — Cao (High)** | Sự cố ảnh hưởng một nhóm người dùng hoặc nguy cơ cao bị khai thác dù chưa xác nhận rò rỉ | Rò rỉ PII trong log ứng dụng/LLM prompt, lỗi xác thực cho phép truy cập chéo 1 tài khoản | **≤ 2 giờ** |
| **P3 — Trung bình (Medium)** | Lỗi cấu hình/lỗ hổng tiềm ẩn chưa phát hiện truy cập trái phép hoặc mất dữ liệu | Cấu hình thiếu header bảo mật, lộ thông tin hệ thống không kèm PII | **≤ 24 giờ** |
| **P4 — Thấp (Low)** | Sự cố vận hành đơn lẻ không liên quan dữ liệu cá nhân | Gián đoạn dịch vụ ngắn không ảnh hưởng tính toàn vẹn dữ liệu | Theo SLA vận hành thường |

---

## 3. Quy trình 6 bước ứng phó sự cố

### Bước 1 — Phát hiện (Detection)
- Nguồn phát hiện: cảnh báo giám sát (UptimeRobot, log Caddy/backend), báo cáo từ người dùng qua `privacy@focusflow.example`, cảnh báo từ sub-processor (Azure, Google, OpenAI, Anthropic, PayOS), hoặc kiểm tra bảo mật nội bộ.
- Ghi nhận ngay mốc thời gian phát hiện (UTC và giờ Việt Nam ICT) và người phát hiện.

### Bước 2 — Cô lập và ngăn chặn (Containment)
- Phối hợp đội vận hành theo [docs_ute/07_minh_chung/tai_lieu_pdf/staging-runbook.pdf](../../docs_ute/07_minh_chung/tai_lieu_pdf/staging-runbook.pdf):
  - Thu hồi / xoay vòng ngay secret nghi ngờ bị lộ (`SECRET_KEY`, `JWT`, `FERNET_KEY`, `GOOGLE_CLIENT_SECRET`, `LLM_API_KEY`, `EMAIL_PASS`). *(Lưu ý: xoay `FERNET_KEY` phải có kế hoạch giải mã/mã hóa lại dữ liệu cũ.)*
  - Thu hồi refresh token hoặc khóa tài khoản bị ảnh hưởng.
  - Ngắt tích hợp bên thứ ba bị sự cố hoặc tạm bật chế độ bảo trì endpoint liên quan.
- **Không xóa log hoặc bằng chứng**; chụp snapshot log (`docker compose logs`, Caddy log) sang nơi lưu trữ hạn chế quyền truy cập.

### Bước 3 — Đánh giá phạm vi & phân loại (Assessment & Triage)
- Xác định:
  - Loại dữ liệu bị ảnh hưởng (tài khoản, hồ sơ học tập, ghi chú, giao dịch, token OAuth).
  - Số lượng người dùng bị ảnh hưởng.
  - Thời điểm xảy ra, thời điểm phát hiện và nguyên nhân gốc rễ.
- Gán mức P1–P4.

### Bước 4 — Leo thang nội bộ tới DPO (Internal Escalation)
- Với sự cố **P1 / P2** có khả năng liên quan dữ liệu cá nhân: thông báo ngay cho **DPO** (`TODO(legal): Họ tên` — `privacy@focusflow.example`) và lãnh đạo đơn vị vận hành (`TODO(legal): Tên đơn vị vận hành`).
- DPO mở hồ sơ sự cố nội bộ và chủ trì quyết định nghĩa vụ thông báo cơ quan nhà nước.

### Bước 5 — Thông báo cơ quan có thẩm quyền (A05) và người dùng

> [!CAUTION]
> **`[Bản nháp — chờ rà soát pháp lý]`** Trước đây **Nghị định 13/2023/NĐ-CP** quy định thời hạn thông báo vi phạm dữ liệu tới **A05** là **72 giờ** kể từ khi xảy ra/phát hiện vi phạm. Bộ phận pháp lý **bắt buộc xác minh lại thời hạn chính xác theo Luật 91/2025/QH15 và Nghị định 356/2025/NĐ-CP trên Công báo** (cũng như quy định trường hợp chậm thông báo có lý do).

- **Thông báo tới A05 (Bộ Công an):**
  - Chuẩn bị nội dung theo mẫu quy định hiện hành: thông tin đơn vị vận hành, mô tả sự cố, loại và số lượng dữ liệu bị ảnh hưởng, thời gian xảy ra/phát hiện, biện pháp khắc phục đã thực hiện, đầu mối liên hệ DPO.
  - Nếu chưa có đủ thông tin trong thời hạn luật định, gửi báo cáo sơ bộ và cập nhật bổ sung khi điều tra hoàn tất.
- **Thông báo tới chủ thể dữ liệu (người dùng bị ảnh hưởng):**
  - Gửi bằng tiếng Việt rõ ràng qua email đã đăng ký hoặc thông báo trong ứng dụng.
  - Nêu rõ: chuyện gì đã xảy ra, loại dữ liệu nào bị ảnh hưởng, FocusFlow đã xử lý gì, hành động khuyến nghị cho người dùng (đổi mật khẩu, thu hồi liên kết Google Calendar, cảnh giác lừa đảo) và kênh liên hệ DPO (`privacy@focusflow.example`).
  - **Không** đưa secret, log thô hoặc dữ liệu của người dùng khác vào thông báo.

### Bước 6 — Khắc phục, khôi phục & hậu kiểm (Post-Incident Review)
- Vá lỗi gốc rễ, bổ sung test hồi quy, rà soát lại quyền truy cập và cấu hình bảo mật.
- Trong vòng **7 ngày làm việc** sau khi đóng sự cố P1/P2, lập báo cáo hậu kiểm (không chứa PII thô) lưu cùng hồ sơ DPIA/CTIA: dòng thời gian, nguyên nhân gốc rễ, hành động phòng ngừa và người chịu trách nhiệm.
- Cập nhật lại [dpia-template-form-09.md](./dpia-template-form-09.md) hoặc [ctia-cross-border-template-form-10.md](./ctia-cross-border-template-form-10.md) nếu sự cố làm thay đổi đánh giá rủi ro.

---

## 4. Danh bạ khẩn cấp (Placeholder)

| Vai trò | Họ tên | Kênh liên hệ |
|---|---|---|
| DPO / Phụ trách PDPL | `TODO(legal)` | `privacy@focusflow.example` / `TODO(legal): SĐT` |
| Người đại diện pháp luật | `TODO(legal)` | `TODO(legal): Email / SĐT` |
| Kỹ thuật / Vận hành hạ tầng (On-call) | `TODO(ops)` | `TODO(ops): Email / SĐT` |
| Đầu mối tiếp nhận A05 | `TODO(legal): cập nhật địa chỉ/cổng nộp chính thức` | `TODO(legal)` |
