# Đặc tả Use Case — Phân hệ 6: Quản trị hệ thống

> Quy ước như `01-account.md`. Mọi UC yêu cầu phiên `role = ADMIN` (tối đa 8 giờ); yêu cầu không đủ quyền bị từ chối 403/401 và ghi audit (BUSR-11). Mọi thao tác thay đổi dữ liệu phát sự kiện kiểm toán gồm Admin, đối tượng, giá trị trước/sau, lý do, IP. Quản trị viên **không** đọc nội dung học tập/prompt của Người học (SRS §2.5).
> Sơ đồ: `../02-use-case/uc-06-administration.puml`

---

## UC-ADM-01 — Khóa / mở khóa tài khoản người dùng

| Mục | Nội dung |
|---|---|
| Mục tiêu | Quản trị viên ngăn hoặc khôi phục quyền truy cập của một tài khoản. |
| Mức | User-Goal |
| Actor chính | Quản trị viên |
| Tiền điều kiện | Đăng nhập với vai trò ADMIN. |
| Đảm bảo thành công | Trạng thái tài khoản `LOCKED`/`ACTIVE` được cập nhật; khi khóa, mọi phiên của tài khoản bị thu hồi; sự kiện audit được ghi. |

**Luồng chính**
1. Quản trị viên tra cứu người dùng theo email, trạng thái, gói.
2. HT hiển thị danh sách (email, họ tên, vai trò, gói, lượt AI đã dùng/hạn mức, số lộ trình `ACTIVE`, trạng thái).
3. Quản trị viên chọn “Khóa” (hoặc “Mở khóa”) và nhập lý do.
4. HT yêu cầu xác nhận.
5. Quản trị viên xác nhận.
6. HT cập nhật trạng thái, thu hồi phiên (khi khóa), ghi audit và hiển thị kết quả.

**Luồng ngoại lệ**
- 3a. Quản trị viên tự khóa chính mình: HT từ chối.
- 6a. Tài khoản đã `DELETED`: HT từ chối.

**Truy vết**: UC-26, FR-ADM-002.

---

## UC-ADM-02 — Điều chỉnh gói và hạn ngạch người dùng

| Mục | Nội dung |
|---|---|
| Mục tiêu | Quản trị viên xử lý trường hợp đặc biệt về gói dịch vụ hoặc hạn ngạch AI. |
| Mức | User-Goal |
| Actor chính | Quản trị viên |
| Tiền điều kiện | Đăng nhập với vai trò ADMIN; đã chọn một người dùng (UC-ADM-01 bước 1–2). |
| Đảm bảo thành công | Gói `FREE ↔ PREMIUM` hoặc hạn ngạch (đặt lại / điều chỉnh) được cập nhật nguyên tử; khi hạ cấp có > 3 lộ trình `ACTIVE` thì áp dụng EDF (OS-04); audit được ghi. |

**Luồng chính**
1. Quản trị viên chọn “Đổi gói” hoặc “Điều chỉnh hạn ngạch” cho người dùng.
2. Quản trị viên nhập giá trị mới và lý do.
3. HT kiểm tra giá trị hợp lệ (hạn mức ≥ số lượt đã dùng, gói hợp lệ).
4. HT yêu cầu xác nhận; Quản trị viên xác nhận.
5. HT cập nhật gói/hạn ngạch trong một giao dịch.
6. HT ghi audit, thông báo cho Người học và hiển thị kết quả.

**Luồng thay thế**
- 5a. Hạ cấp xuống FREE khi có > 3 lộ trình `ACTIVE`: HT giữ 3 lộ trình có hạn chót sớm nhất, chuyển phần còn lại `PAUSED` (qua sự kiện).

**Luồng ngoại lệ**
- 3a. Giá trị không hợp lệ: HT báo lỗi; quay lại bước 2.

**Truy vết**: UC-26, FR-ADM-002, OS-02, OS-04.

---

## UC-ADM-03 — Đối soát giao dịch thanh toán

| Mục | Nội dung |
|---|---|
| Mục tiêu | Quản trị viên xử lý giao dịch bị lệch trạng thái (webhook trễ/mất). |
| Mức | User-Goal |
| Actor chính | Quản trị viên |
| Actor phụ | Cổng thanh toán |
| Tiền điều kiện | Đăng nhập với vai trò ADMIN. |
| Đảm bảo thành công | Trạng thái giao dịch khớp với cổng; nếu cổng xác nhận đã thanh toán thì quyền lợi Premium được kích hoạt một lần (lũy đẳng); audit được ghi. |

**Luồng chính**
1. Quản trị viên tra cứu giao dịch theo mã đơn, email, khoảng thời gian, trạng thái.
2. HT hiển thị danh sách và chi tiết giao dịch.
3. Quản trị viên chọn “Đối soát với cổng” cho giao dịch `PENDING`/`EXPIRED`.
4. HT truy vấn trạng thái đơn tại Cổng thanh toán.
5. Cổng trả trạng thái.
6. HT cập nhật giao dịch theo kết quả (dùng chung logic của UC-ACC-11), ghi audit và hiển thị.

**Luồng thay thế**
- 3a. Quản trị viên chọn “Hủy đơn” cho đơn `PENDING`: HT chuyển `CANCELLED`, ghi audit.
- 5a. Cổng báo chưa thanh toán: HT giữ/chuyển trạng thái tương ứng, không cấp quyền lợi.

**Luồng ngoại lệ**
- 4a. Cổng lỗi/timeout: HT báo không đối soát được, giữ nguyên trạng thái.

**Truy vết**: UC-27, FR-ADM-002 (đối soát).

---

## UC-ADM-04 — Giám sát vận hành và chất lượng AI

| Mục | Nội dung |
|---|---|
| Mục tiêu | Quản trị viên nắm sức khỏe hệ thống, chi phí và chất lượng dịch vụ AI. |
| Mức | User-Goal |
| Actor chính | Quản trị viên |
| Tiền điều kiện | Đăng nhập với vai trò ADMIN. |
| Đảm bảo thành công | Dashboard hiển thị: người dùng & chuyển đổi, tiêu thụ AI (lượt gọi, token, độ trễ, chi phí — ghi rõ phần chưa định giá), giao dịch & doanh thu, tỷ lệ lỗi/timeout, trạng thái dịch vụ, chỉ số chất lượng AI. |

**Luồng chính**
1. Quản trị viên mở Dashboard và chọn khoảng thời gian.
2. HT tổng hợp chỉ số từ nhật ký sử dụng AI, giao dịch, người dùng, telemetry chất lượng.
3. HT kiểm tra tình trạng các dịch vụ phụ thuộc (CSDL, hàng đợi, nhà cung cấp AI).
4. HT hiển thị thẻ chỉ số và biểu đồ (≤ 500 ms).

**Luồng thay thế**
- 2a. Có lượt gọi chưa có giá model: HT hiển thị tổng chi phí là “chưa đầy đủ” kèm số lượt thiếu giá.

**Truy vết**: UC-28, FR-ADM-003.

---

## UC-ADM-05 — Cấu hình nhà cung cấp AI

| Mục | Nội dung |
|---|---|
| Mục tiêu | Quản trị viên thay nhà cung cấp, URL, khóa API, model và giá model cho các workflow mới mà không khởi động lại hệ thống. |
| Mức | User-Goal |
| Actor chính | Quản trị viên |
| Actor phụ | Nhà cung cấp LLM (kiểm tra kết nối) |
| Tiền điều kiện | Đăng nhập với vai trò ADMIN. |
| Đảm bảo tối thiểu | Khóa API không bao giờ trả về dạng rõ/mã hóa (chỉ 4 ký tự cuối) và không xuất hiện trong log. |
| Đảm bảo thành công | Phiên bản cấu hình mới `active` (bản cũ chuyển inactive, lịch sử được giữ); khóa mã hóa Fernet; cache runtime được làm mới (≤ 15 giây). |

**Luồng chính**
1. Quản trị viên mở “Cấu hình AI”; HT hiển thị cấu hình hiện tại (khóa che, chỉ 4 ký tự cuối) và lịch sử.
2. Quản trị viên sửa nhà cung cấp, URL, model, khóa (để trống = giữ khóa cũ), giá model (tùy chọn).
3. Quản trị viên chọn “Kiểm tra kết nối”.
4. HT kiểm tra URL (HTTPS, không IP nội bộ) và gửi yêu cầu thử tới Nhà cung cấp LLM bằng cấu hình **chưa lưu** (timeout 15 giây, 5 lần/phút).
5. HT hiển thị kết quả kiểm tra.
6. Quản trị viên chọn “Lưu”.
7. HT kiểm tra phiên bản (khóa lạc quan), mã hóa khóa, lưu phiên bản mới, vô hiệu bản cũ, ghi audit, làm mới cache.

**Luồng thay thế**
- 6a. Lưu khi chưa kiểm tra hoặc form đã đổi sau khi kiểm tra: HT yêu cầu xác nhận trước khi lưu.
- 2a. Model chưa có giá: cho phép lưu, đánh dấu `UNPRICED`.

**Luồng ngoại lệ**
- 4a. URL không an toàn: HT từ chối.
- 5a. Kiểm tra thất bại: HT báo lỗi đã chuẩn hóa (không trả nguyên văn lỗi SDK).
- 7a. Phiên bản lệch (người khác đã lưu): HT trả 409, yêu cầu tải lại.

**Truy vết**: `TODO(spec)` — đề xuất `2026-12-admin-ai-provider-config.md` (bảng `ai_provider_configs` đã duyệt 04/12/2026).

---

## UC-ADM-06 — Cấu hình danh mục gói dịch vụ

| Mục | Nội dung |
|---|---|
| Mục tiêu | Quản trị viên thay giá và quyền lợi gói Premium mà không sửa code, không ảnh hưởng giao dịch đã tạo. |
| Mức | User-Goal |
| Actor chính | Quản trị viên |
| Tiền điều kiện | Đăng nhập với vai trò ADMIN. |
| Đảm bảo tối thiểu | Giao dịch đã tạo giữ nguyên giá đã chốt (`plan_snapshot`). |
| Đảm bảo thành công | Phiên bản danh mục mới (`billing_plan_versions.version + 1`) có hiệu lực cho đơn mới; audit được ghi. |

**Luồng chính**
1. Quản trị viên mở “Danh mục gói”; HT hiển thị phiên bản hiện hành và lịch sử.
2. Quản trị viên sửa giá (VND), thời hạn, hạn ngạch AI, số lộ trình `ACTIVE`.
3. HT kiểm tra giá trị hợp lệ (giá > 0, hạn mức ≥ mức FREE).
4. Quản trị viên xác nhận lưu.
5. HT lưu phiên bản mới (khóa lạc quan theo `version`), ghi audit, làm mới cache danh mục.

**Luồng thay thế**
- 1a. Quản trị viên chọn “Khôi phục” một phiên bản cũ: HT tạo phiên bản mới có nội dung bản cũ; tiếp bước 5.

**Luồng ngoại lệ**
- 3a. Giá trị không hợp lệ: HT báo lỗi; quay lại bước 2.
- 5a. Phiên bản lệch (người khác đã lưu): HT trả 409, yêu cầu tải lại.

**Truy vết**: `TODO(spec)` FR-X-07 — đề xuất `docs/srs/proposals/2026-12-admin-billing-catalog.md`, `AdminUpdateBillingCatalogUseCase`.

