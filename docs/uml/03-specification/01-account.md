# Đặc tả Use Case — Phân hệ 1: Tài khoản & Gói dịch vụ

> Mẫu: Cockburn (fully dressed, rút gọn). Quy ước: **HT** = Hệ thống FocusFlow. Luồng thay thế/ngoại lệ đánh số theo bước gốc (`3a`). Business Rule tham chiếu mã SRS (BUSR-xx, OS-xx) hoặc mã cục bộ `BR-ACC-xx`.
> Sơ đồ: `../02-use-case/uc-01-account.puml` · Activity: `../04-activity/01-account/` · Sequence: `../07-sequence/01-account/`

---

## UC-ACC-01 — Đăng ký tài khoản

| Mục | Nội dung |
|---|---|
| Mục tiêu | Khách tạo tài khoản Người học để bắt đầu dùng FocusFlow. |
| Mức / Phạm vi | User-Goal / Hệ thống FocusFlow |
| Actor chính | Khách |
| Actor phụ | Dịch vụ email |
| Trigger | Khách chọn “Đăng ký”. |
| Tiền điều kiện | Khách chưa đăng nhập. |
| Đảm bảo tối thiểu | Không tạo tài khoản khi chưa xác minh email; mật khẩu không bao giờ lưu dạng rõ. |
| Đảm bảo thành công | Tài khoản `ACTIVE`, `role = LEARNER`, `tier = FREE`, hạn ngạch AI 30 lượt/tháng; phiên đăng nhập được cấp qua cookie HttpOnly. |

**Luồng chính**
1. Khách nhập họ tên, email, mật khẩu, xác nhận mật khẩu, múi giờ.
2. HT kiểm tra định dạng email và độ mạnh mật khẩu (BR-ACC-01).
3. HT kiểm tra email chưa được dùng.
4. HT sinh mã xác minh (OTP) và yêu cầu Dịch vụ email gửi tới địa chỉ đã nhập.
5. Khách nhập mã xác minh.
6. HT kiểm tra mã hợp lệ, còn hạn.
7. HT băm mật khẩu (Argon2id), tạo tài khoản và hạn ngạch AI ban đầu.
8. HT cấp phiên đăng nhập và chuyển Người học tới màn hình tạo mục tiêu.

**Luồng thay thế**
- 5a. Khách yêu cầu gửi lại mã: HT gửi lại mã mới (giới hạn tần suất), quay lại bước 5.

**Luồng ngoại lệ**
- 2a. Dữ liệu không hợp lệ: HT chỉ rõ tiêu chí chưa đạt; quay lại bước 1.
- 3a. Email đã tồn tại: HT báo “Email đã được sử dụng”; kết thúc.
- 6a. Mã sai hoặc hết hạn: HT báo lỗi; quay lại bước 5 (hoặc 5a).

**Business Rules**: BR-ACC-01 Mật khẩu ≥ 8 ký tự, có chữ hoa, chữ thường, số, ký tự đặc biệt · BUSR-01 · OS-02 (hạn ngạch FREE).
**Truy vết**: UC-01, FR-AUTH-001. **Ghi chú**: bước 4–6 theo API thực tế (mâu thuẫn C2 trong danh mục).

---

## UC-ACC-02 — Đăng nhập

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người dùng đã đăng ký truy cập không gian làm việc theo vai trò. |
| Mức | User-Goal |
| Actor chính | Người dùng đã đăng ký (Người học / Quản trị viên) |
| Trigger | Người dùng gửi biểu mẫu đăng nhập. |
| Tiền điều kiện | Tài khoản tồn tại. |
| Đảm bảo tối thiểu | Không tiết lộ trường nào sai; không cấp phiên khi thông tin sai. |
| Đảm bảo thành công | Access token 15 phút + refresh token xoay vòng trong cookie HttpOnly; Người học vào Tiêu điểm hôm nay, Quản trị viên vào Admin Portal. |

**Luồng chính**
1. Người dùng nhập email và mật khẩu.
2. HT tìm tài khoản, kiểm tra trạng thái không bị khóa.
3. HT đối chiếu mật khẩu băm.
4. HT cấp phiên theo vai trò (BR-ACC-02) và điều hướng tới màn hình tương ứng.

**Luồng thay thế**
- 4a. Access token hết hạn khi đang dùng: HT xoay vòng refresh token, cấp cặp token mới, không gián đoạn thao tác.
- 4b. Người dùng chọn “Đăng xuất”: HT thu hồi phiên hiện tại, xóa cookie, về trang đăng nhập.

**Luồng ngoại lệ**
- 2a. Tài khoản bị khóa: HT từ chối (403), hướng dẫn liên hệ Quản trị viên; kết thúc.
- 3a. Sai thông tin: HT báo “Thông tin đăng nhập không chính xác”; quay lại bước 1.
- 4a1. Phát hiện refresh token đã dùng lại: HT thu hồi toàn bộ họ phiên, yêu cầu đăng nhập lại.

**Business Rules**: BR-ACC-02 Phiên Người học tối đa 7 ngày (RTR); phiên ADMIN tuyệt đối 8 giờ · BUSR-11.
**Truy vết**: UC-02, FR-AUTH-002, FR-ADM-001.

---

## UC-ACC-03 — Đặt lại mật khẩu

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người dùng quên mật khẩu tự lấy lại quyền truy cập. |
| Mức | User-Goal |
| Actor chính | Người dùng đã đăng ký |
| Actor phụ | Dịch vụ email |
| Trigger | Người dùng chọn “Quên mật khẩu”. |
| Tiền điều kiện | Người dùng truy cập được hộp thư đã đăng ký. |
| Đảm bảo tối thiểu | Phản hồi không làm lộ email có tồn tại hay không. |
| Đảm bảo thành công | Mật khẩu mới được lưu (Argon2id); mọi phiên cũ bị thu hồi; sự kiện ghi audit. |

**Luồng chính**
1. Người dùng nhập email đã đăng ký.
2. HT hiển thị thông báo trung lập “Nếu email tồn tại, mã đã được gửi”.
3. HT (khi tài khoản tồn tại) sinh mã OTP 6 số hạn 5 phút, yêu cầu Dịch vụ email gửi đi.
4. Người dùng nhập mã OTP.
5. HT xác minh mã và cấp token đặt lại hạn 10 phút.
6. Người dùng nhập mật khẩu mới.
7. HT kiểm tra độ mạnh, lưu mật khẩu mới, vô hiệu mã, thu hồi mọi phiên.
8. HT chuyển về trang đăng nhập với thông báo thành công.

**Luồng ngoại lệ**
- 3a. Email không tồn tại hoặc tài khoản bị khóa: HT không gửi thư nhưng vẫn hiển thị thông báo bước 2.
- 5a. Mã sai, hết hạn hoặc đã dùng: HT báo lỗi; người dùng yêu cầu mã mới (quay lại bước 1).
- 7a. Mật khẩu không đạt chuẩn: HT chỉ rõ tiêu chí; quay lại bước 6.

**Business Rules**: BR-ACC-01 · BR-ACC-03 Mã dùng một lần, hết hạn sau 5 phút, sai quá số lần cho phép thì phải xin mã mới.
**Truy vết**: FR-AUTH-004 (mâu thuẫn C1: OTP thay cho liên kết).

---

## UC-ACC-04 — Đổi mật khẩu

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người dùng đang đăng nhập thay mật khẩu chủ động. |
| Mức | User-Goal |
| Actor chính | Người dùng đã đăng ký |
| Tiền điều kiện | Đã đăng nhập. |
| Đảm bảo thành công | Mật khẩu mới có hiệu lực; các phiên khác bị thu hồi. |

**Luồng chính**
1. Người dùng nhập mật khẩu hiện tại và mật khẩu mới (hai lần).
2. HT xác minh mật khẩu hiện tại.
3. HT kiểm tra độ mạnh mật khẩu mới và khác mật khẩu cũ.
4. HT lưu mật khẩu mới, thu hồi các phiên khác, ghi audit.
5. HT xác nhận thành công.

**Luồng ngoại lệ**
- 2a. Mật khẩu hiện tại sai: HT từ chối; quay lại bước 1.
- 3a. Mật khẩu mới không đạt chuẩn: HT chỉ rõ tiêu chí; quay lại bước 1.

**Business Rules**: BR-ACC-01.
**Truy vết**: FR-AUTH-005 — API `/change-password`.

---

## UC-ACC-05 — Cập nhật hồ sơ cá nhân

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học chỉnh thông tin cá nhân và tùy chọn sử dụng. |
| Mức | User-Goal |
| Actor chính | Người học |
| Tiền điều kiện | Đã đăng nhập. |
| Đảm bảo thành công | Họ tên, múi giờ IANA và cấu hình không gian học được lưu; múi giờ mới được dùng làm mốc ngày cho lịch và quét quá hạn. |

**Luồng chính**
1. Người học mở trang Hồ sơ.
2. HT hiển thị thông tin hiện tại.
3. Người học sửa họ tên, múi giờ; cấu hình không gian học lưu qua API riêng `/sessions/studio-config`.
4. HT kiểm tra họ tên 2–100 ký tự và múi giờ thuộc danh mục IANA.
5. HT lưu thay đổi và xác nhận.

**Luồng ngoại lệ**
- 4a. Dữ liệu không hợp lệ: HT báo lỗi cụ thể; quay lại bước 3.

**Business Rules**: BUSR-06 (ranh giới ngày theo múi giờ người học).
**Truy vết**: UC-03, FR-AUTH-003.

---

## UC-ACC-06 — Cấu hình thời gian rảnh

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học khai báo quỹ thời gian có thể học để HT xếp lịch đúng thực tế. |
| Mức | User-Goal |
| Actor chính | Người học |
| Tiền điều kiện | Đã đăng nhập. |
| Đảm bảo thành công | Cấu hình Mode A (giờ/ngày) hoặc Mode B (khung giờ + mức năng lượng) được lưu; sự kiện “thời gian rảnh thay đổi” được phát; các bản nháp cũ được tính lại tính khả thi. Người học tự chọn tối ưu lại **chỉ Schedule** (không tạo lại Roadmap). |

**Luồng chính**
1. Người học mở cài đặt Thời gian rảnh và chọn chế độ.
2. Người học nhập: Mode A — số giờ cho từng ngày và buổi ưu tiên; Mode B — các khung giờ theo ngày kèm mức năng lượng.
3. HT kiểm tra giới hạn (BR-ACC-04).
4. HT lưu cấu hình và ghi sự kiện `AvailabilityUpdatedEvent` vào outbox.
5. HT thông báo đã lưu và đề nghị tối ưu lại lịch cho các lộ trình đang chạy (bản nháp — UC-PLAN-04 luồng 1a).

**Luồng ngoại lệ**
- 3a. Giá trị ngoài giới hạn hoặc khung giờ chồng lấn: HT báo lỗi cụ thể; quay lại bước 2.

**Business Rules**: BR-ACC-04 Mode A: 0.5–14 giờ/ngày (OS-06); Mode B: mỗi khung ≥ 30 phút, không chồng lấn trong cùng ngày · BUSR-03.
**Truy vết**: UC-03, FR-AVAIL-001..003.

---

## UC-ACC-07 — Quản lý bộ nhớ người học

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học xem và kiểm soát những gì HT “ghi nhớ” về thói quen học của mình. |
| Mức | User-Goal |
| Actor chính | Người học |
| Tiền điều kiện | Đã đăng nhập. |
| Đảm bảo thành công | Mục bộ nhớ được xác nhận / từ chối / chỉnh sửa, hoặc toàn bộ bộ nhớ được đặt lại về Cold Start. |

**Luồng chính**
1. Người học mở “Bộ nhớ học tập”.
2. HT hiển thị các mục theo 4 nhóm (PROFILE, BEHAVIORAL, KNOWLEDGE, INTERACTION) với tầng nhận thức, bằng chứng, độ tin cậy.
3. Người học chọn một mục và Xác nhận / Từ chối / Sửa giá trị.
4. HT cập nhật mục; giá trị do người học khai báo trở thành `EXPLICIT`, `CONFIRMED`.
5. HT hiển thị danh sách đã cập nhật.

**Luồng thay thế**
- 3a. Người học chọn “Đặt lại toàn bộ”: HT yêu cầu xác nhận, xóa mục suy luận, đặt hồ sơ về Cold Start.

**Business Rules**: BR-ACC-05 Nhận định `INFERRED` không bao giờ ghi đè khai báo `EXPLICIT`; mục bị từ chối không được dùng làm ngữ cảnh AI.
**Truy vết**: UC-03, FR-PROFILE-001.

---

## UC-ACC-08 — Xem thông báo

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học nắm các sự kiện quan trọng (quá hạn, đề xuất sẵn sàng, kết quả kiểm chứng, thanh toán). |
| Mức | User-Goal |
| Actor chính | Người học |
| Tiền điều kiện | Đã đăng nhập. |
| Đảm bảo thành công | Thông báo đã xem được đánh dấu đã đọc. |

**Luồng chính**
1. Người học mở trung tâm thông báo.
2. HT hiển thị danh sách thông báo mới nhất trước, số chưa đọc.
3. Người học chọn một thông báo.
4. HT đánh dấu đã đọc và điều hướng tới tài nguyên liên quan.

**Luồng thay thế**
- 3a. Người học chọn “Đánh dấu tất cả đã đọc”: HT cập nhật toàn bộ.

**Truy vết**: FR-NOTIF-001 — bảng `notifications`, API `/notifications`.

---

## UC-ACC-09 — Xóa tài khoản

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học thực hiện Quyền được lãng quên (GDPR Điều 17). |
| Mức | User-Goal |
| Actor chính | Người học |
| Actor phụ | Dịch vụ email (gửi OTP cho tài khoản đăng nhập Google) |
| Tiền điều kiện | Đã đăng nhập. |
| Đảm bảo tối thiểu | Không xóa khi xác minh thất bại hoặc còn giao dịch `PENDING`. |
| Đảm bảo thành công | PII bị ẩn danh, `status = DELETED`; công việc tương lai bị hủy; giao dịch thanh toán được giữ ở dạng ẩn danh; phiên bị thu hồi. |

**Luồng chính**
1. Người học chọn “Xóa tài khoản vĩnh viễn”.
2. HT hiển thị cảnh báo hậu quả không thể hoàn tác.
3. Người học nhập mật khẩu và xác nhận.
4. HT xác minh mật khẩu (hoặc mã OTP) và kiểm tra không có giao dịch `PENDING`.
5. HT thực hiện trong một giao dịch: ẩn danh PII, hủy công việc tương lai, vô hiệu WebCal và kết nối lịch, ẩn danh liên kết giao dịch thanh toán.
6. HT xóa cookie và chuyển về trang chủ với thông báo đã xóa.

**Luồng ngoại lệ**
- 3a. Tài khoản đăng nhập bằng Google (không có mật khẩu): Người học yêu cầu mã OTP; HT gửi mã qua Dịch vụ email (giới hạn tần suất); Người học nhập mã; tiếp bước 4.
- 4a. Mật khẩu / OTP sai: HT từ chối; kết thúc.
- 4b. Có giao dịch `PENDING`: HT từ chối, đề nghị chờ giao dịch kết thúc; kết thúc.

**Business Rules**: FR-PROFILE-002 (5 quy tắc).
**Truy vết**: UC-03, FR-PROFILE-002.

---

## UC-ACC-10 — Nâng cấp gói Premium

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học mua gói Premium để tăng số lộ trình và hạn ngạch AI. |
| Mức | User-Goal |
| Actor chính | Người học |
| Actor phụ | Cổng thanh toán |
| Tiền điều kiện | Đã đăng nhập; gói hiện tại `FREE` hoặc Premium sắp hết hạn. |
| Đảm bảo tối thiểu | Không nâng cấp khi chưa có xác nhận thanh toán từ cổng. |
| Đảm bảo thành công | Đơn `PaymentTransaction` được tạo (`PENDING`, hạn 15 phút); Người học nhận liên kết/QR thanh toán. Việc nâng gói xảy ra trong UC-ACC-11. |

**Luồng chính**
1. Người học mở trang Gói dịch vụ.
2. HT hiển thị so sánh quyền lợi FREE / PREMIUM.
3. Người học chọn Premium và cổng thanh toán.
4. HT kiểm tra không có đơn `PENDING` còn hạn.
5. HT tạo đơn `PENDING` và yêu cầu Cổng thanh toán khởi tạo phiên thanh toán.
6. Cổng thanh toán trả về liên kết thanh toán / mã QR.
7. HT chuyển Người học sang trang thanh toán.
8. Người học hoàn tất thanh toán trên cổng; HT hiển thị trạng thái chờ xác nhận.

**Luồng thay thế**
- 4a. Đã có đơn `PENDING` còn hạn: HT dùng lại liên kết của đơn đó; tiếp tục bước 7.
- 8a. Người học hủy thanh toán: HT chuyển đơn sang `CANCELLED`; gói giữ nguyên.

**Luồng ngoại lệ**
- 5a. Cổng thanh toán lỗi/timeout: HT đánh dấu đơn `FAILED`, báo thử lại sau; kết thúc.

**Business Rules**: OS-02 (FREE 3 lộ trình/30 lượt; PREMIUM 15 lộ trình/300 lượt) · BR-ACC-06 Mỗi người học tối đa 1 đơn `PENDING` còn hạn.
**Truy vết**: UC-04, FR-QUOTA-002.

---

## UC-ACC-11 — Xử lý kết quả thanh toán

| Mục | Nội dung |
|---|---|
| Mục tiêu | Cổng thanh toán báo kết quả để HT kích hoạt hoặc hủy quyền lợi Premium. |
| Mức | System-Goal |
| Actor chính | Cổng thanh toán |
| Trigger | Cổng gửi webhook/IPN. |
| Tiền điều kiện | Đơn thanh toán tồn tại. |
| Đảm bảo tối thiểu | Webhook sai chữ ký bị từ chối và ghi audit; webhook trùng không cộng quyền lợi hai lần. |
| Đảm bảo thành công | Đơn `PAID`; tài khoản `PREMIUM`, hạn ngạch 300 lượt, ngày hết hạn gói; Người học nhận thông báo. |

**Luồng chính**
1. Cổng thanh toán gửi thông báo kết quả kèm chữ ký.
2. HT kiểm tra chữ ký HMAC-SHA256.
3. HT tìm đơn theo mã tham chiếu và kiểm tra tính lũy đẳng.
4. HT chuyển đơn sang `PAID`, nâng tài khoản lên `PREMIUM` và cập nhật hạn ngạch trong một giao dịch.
5. HT tạo thông báo cho Người học và phản hồi `200 OK` cho cổng.

**Luồng thay thế**
- 3a. Đơn đã ở trạng thái cuối (`PAID`…): HT phản hồi `200 OK`, không thay đổi gì.
- 4a. Kết quả là thất bại/hủy: HT chuyển đơn sang `FAILED`/`CANCELLED`, gói giữ nguyên; tiếp tục bước 5.

**Luồng ngoại lệ**
- 2a. Chữ ký không hợp lệ: HT từ chối (400/401), ghi audit; kết thúc.
- 3b. Không tìm thấy đơn: HT phản hồi lỗi, ghi audit; kết thúc.

**Business Rules**: BUSR-11 · Tập trạng thái `{PENDING, PAID, FAILED, CANCELLED, EXPIRED}`.
**Truy vết**: UC-05, FR-QUOTA-002.

---

## UC-ACC-12 — Làm mới hạn ngạch và hạ cấp gói hết hạn ⏱

| Mục | Nội dung |
|---|---|
| Mục tiêu | Bảo đảm quyền lợi hạn ngạch và gói dịch vụ của Người học đúng chu kỳ. |
| Mức | System-Goal |
| Actor thụ hưởng | Người học |
| Trigger | TimeEvent: 00:00 ngày 01 hằng tháng (làm mới hạn ngạch); hằng ngày (hạ cấp gói hết hạn); định kỳ (dọn đơn/giữ chỗ treo). |
| Đảm bảo thành công | Hạn ngạch tháng được đặt lại theo gói; tài khoản Premium hết hạn chuyển `FREE`; lộ trình vượt trần chuyển `PAUSED`; đơn quá hạn chuyển `EXPIRED`; giữ chỗ quota quá hạn chuyển `EXPIRED`. |

**Luồng chính**
1. Đến thời điểm đầu chu kỳ, HT chọn các tài khoản cần làm mới hạn ngạch.
2. HT đặt `used_calls = 0` và hạn mức theo gói hiện tại.
3. HT tìm tài khoản Premium đã quá ngày hết hạn.
4. HT hạ cấp các tài khoản đó về `FREE`.
5. Nếu tài khoản có > 3 lộ trình `ACTIVE`, HT giữ 3 lộ trình có `target_date` sớm nhất, chuyển phần còn lại sang `PAUSED` (OS-04 EDF).
6. HT gửi thông báo trong ứng dụng cho Người học bị ảnh hưởng.

**Luồng thay thế**
- 1a. Đến lượt quét dọn: HT chuyển đơn `PENDING` quá 15 phút sang `EXPIRED` và giữ chỗ quota quá hạn sang `EXPIRED` (BR-ACC-07).

**Business Rules**: OS-02, OS-04 · BR-ACC-07 Giữ chỗ quota hết hạn không bị tính vào lượt đã dùng (BUSR-10).
**Truy vết**: UC-06, FR-QUOTA-001, FR-QUOTA-002.

---

## UC-ACC-13 — Xuất dữ liệu cá nhân

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học nhận bản sao toàn bộ dữ liệu cá nhân của mình (quyền truy cập và di chuyển dữ liệu). |
| Mức | User-Goal |
| Actor chính | Người học |
| Tiền điều kiện | Đã đăng nhập. |
| Đảm bảo tối thiểu | Chỉ xuất dữ liệu thuộc đúng `user_id`; không chứa bí mật (băm mật khẩu, token OAuth, token WebCal). |
| Đảm bảo thành công | Tệp JSON (schema 1.1) gồm tài khoản, cài đặt riêng tư, lịch sử đồng ý, hồ sơ thói quen, bộ nhớ người học, thời gian rảnh, lộ trình, Task, phiên học và số liệu tổng hợp; sự kiện ghi `audit_logs`. |

**Luồng chính**
1. Người học mở trang Quyền riêng tư và chọn “Xuất dữ liệu”.
2. HT thu thập dữ liệu của Người học từ các context qua Query Port.
3. HT loại bỏ trường bí mật và đóng gói JSON.
4. HT ghi audit và trả tệp để tải về.

**Luồng ngoại lệ**
- 2a. Vượt giới hạn 5 lần/giờ: HT từ chối, báo thời điểm được xuất lại.

**Truy vết**: FR-PRIVACY-001 — `ExportAccountDataUseCase`, migration 0026 (PDPL).

---

## UC-ACC-14 — Quản lý quyền riêng tư

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học kiểm soát việc HT xử lý dữ liệu của mình: đồng ý điều khoản, bật/tắt mục đích xử lý tùy chọn, xóa bộ nhớ AI. |
| Mức | User-Goal |
| Actor chính | Người học |
| Tiền điều kiện | Đã đăng nhập. |
| Đảm bảo tối thiểu | Không xử lý dữ liệu cho mục đích tùy chọn khi chưa có đồng ý hợp lệ. |
| Đảm bảo thành công | Mỗi thay đổi tạo một bản ghi `user_consents` (mục đích, phiên bản chính sách, nguồn, IP băm); khi xóa bộ nhớ AI, `learner_memory_items` và `learner_concept_masteries` bị xóa hẳn, có ghi `audit_logs`. |

**Luồng chính**
1. Người học mở trang Quyền riêng tư.
2. HT hiển thị các mục đích xử lý, trạng thái đồng ý và phiên bản chính sách.
3. Người học bật/tắt mục đích tùy chọn (cá nhân hóa bằng bộ nhớ AI, phân tích, hạn chế xử lý).
4. HT lưu bản ghi đồng ý mới và cập nhật cài đặt riêng tư trong một giao dịch, ghi audit.
5. HT hiển thị cài đặt đã cập nhật.

**Luồng thay thế**
- 1a. Tài khoản mới đăng nhập bằng Google chưa đồng ý điều khoản: HT yêu cầu đồng ý điều khoản, chính sách và xác nhận đủ 16 tuổi trước khi dùng hệ thống; lưu đồng ý; kết thúc.
- 3a. Người học chọn “Xóa bộ nhớ AI”: HT yêu cầu xác nhận, xóa toàn bộ mục bộ nhớ và mức thành thạo khái niệm, ghi audit.

**Luồng ngoại lệ**
- 1a1. Người học không đồng ý điều khoản bắt buộc: HT không cho tiếp tục sử dụng.

**Truy vết**: FR-PRIVACY-002 — `AcceptConsentsUseCase`, `UpdatePrivacySettingsUseCase`, `PurgeAiMemoryUseCase`, bảng `user_consents`.

