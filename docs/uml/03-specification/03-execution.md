# Đặc tả Use Case — Phân hệ 3: Thực thi học tập & Lịch ngoại vi

> Quy ước như `01-account.md`. Trạng thái dẫn xuất của Task (`OVERDUE`, `BLOCKED`, `STALLED`) được **tính khi truy vấn**, không lưu bền vững (SRS §6.2).
> Sơ đồ: `../02-use-case/uc-03-execution.puml`

---

## UC-EXEC-01 — Xem lịch học và Tiêu điểm hôm nay

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học biết ngay hôm nay cần học gì và vì sao. |
| Mức | User-Goal |
| Actor chính | Người học |
| Tiền điều kiện | Đã đăng nhập. |
| Đảm bảo thành công | Hiển thị Task tiếp theo, lý do (Milestone, Task được mở khóa), hai lựa chọn bắt đầu (chuẩn / MVS 10 phút) và lịch tuần. |

**Luồng chính**
1. Người học mở trang chủ.
2. HT xác định “hôm nay” theo múi giờ Người học.
3. HT chọn Task tiếp theo (ưu tiên đến hạn, không `BLOCKED`) và lý do học.
4. HT hiển thị Tiêu điểm hôm nay, mục “Cần chú ý” (Task `OVERDUE`, số lượt dời lịch còn trong tuần) và Backlog.
5. Người học chuyển sang xem lịch tuần; HT hiển thị Task chính thức theo ngày/khung giờ và trạng thái.

**Luồng thay thế**
- 3a. Có phiên trước chưa kết thúc vì thiếu đúc kết (`pending_takeaway`): HT mời bổ sung đúc kết, không chặn phiên mới — xem UC-EXEC-07.
- 3b. Lộ trình đang `DORMANT` (≥ 7 ngày không học): HT ẩn cảnh báo đỏ, mời thực hiện UC-ADAPT-04.
- 3c. Không có Task hôm nay: HT hiển thị trạng thái trống và gợi ý lấy Task từ Backlog.

**Truy vết**: UC-13, FR-SCHEDULE-001, FR-SESSION-001.

---

## UC-EXEC-02 — Dời lịch công việc thủ công

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học chủ động chuyển một Task sang ngày khác (hoặc xếp Task từ Backlog). |
| Mức | User-Goal |
| Actor chính | Người học |
| Tiền điều kiện | Task chưa hoàn thành thuộc lộ trình `ACTIVE`. |
| Đảm bảo tối thiểu | Ngày cũ được giữ nếu kiểm định thất bại. |
| Đảm bảo thành công | `scheduled_date` mới được lưu, ghi `ScheduleChangeLog` (kèm lý do gián đoạn). |

**Luồng chính**
1. Người học chọn Task và ngày mới (hoặc chọn Task trong Backlog và ngày học).
2. Người học tùy chọn ghi nguyên nhân (bận đột xuất, khó hơn dự kiến, mệt…).
3. HT thực hiện **UC-PLAN-09 Kiểm định lịch học**.
4. HT cập nhật ngày học và ghi nhật ký thay đổi.
5. HT hiển thị lịch đã cập nhật.

**Extension point**: `Task bị STALLED` (tại bước 1) — UC-EXEC-06.

**Luồng thay thế**
- 1a. Task `STALLED` (`reschedule_count ≥ 3`): HT khóa dời tự do, đưa ra 3 lựa chọn: chia nhỏ bằng AI (UC-EXEC-06) / Cam kết ngày mới (phiên ≥ 15 phút; hoàn thành đúng cam kết thì `reschedule_count = 0`) / đưa về Backlog.
- 1b. Người học đưa Task về Backlog: HT đặt `scheduled_date = NULL`, xếp hạng trong hàng đợi phục hồi.
- 3a. Soft Overflow: HT xin xác nhận; từ chối → quay lại bước 1.

**Luồng ngoại lệ**
- 3b. Vi phạm DAG hoặc quá tải: HT giữ ngày cũ, hiển thị lý do; quay lại bước 1.

**Business Rules**: BR-EXEC-01 Thứ tự Backlog: số Task hậu kế bị chặn ↓, thứ tự Milestone ↑, `reschedule_count` ↓, thời lượng ↑ (FR-TASK-002).
**Truy vết**: UC-13, FR-SCHEDULE-001, FR-TASK-002, FR-ADAPT-003.

---

## UC-EXEC-03 — Đánh dấu hoàn thành công việc

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học ghi nhận nhanh một Task đã học xong (hoặc mở lại). |
| Mức | User-Goal |
| Actor chính | Người học |
| Tiền điều kiện | Task thuộc Người học, không `CANCELLED`. |
| Đảm bảo thành công | Task `COMPLETED`, `completed_at` được ghi, `reschedule_count = 0`; tiến độ lộ trình cập nhật; lộ trình chuyển `COMPLETED` khi 100% Task xong. |

**Luồng chính**
1. Người học tick hoàn thành một Task.
2. HT kiểm tra quyền sở hữu và trạng thái Task.
3. HT chuyển Task `COMPLETED`, cập nhật tiến độ.
4. HT kiểm tra nếu toàn bộ Task không bị hủy đã xong thì chuyển lộ trình `COMPLETED` và chúc mừng.

**Luồng thay thế**
- 1a. Người học bỏ tick: HT chuyển Task về `TODO`, xóa `completed_at`, tính lại tiến độ.

**Luồng ngoại lệ**
- 2a. Lộ trình đã `ARCHIVED`/`COMPLETED`: HT từ chối (chỉ đọc).

**Truy vết**: UC-13, FR-TASK-001, §6.1, §6.2.

---

## UC-EXEC-04 — Thực hiện phiên học tập trung

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học học tập trung theo Task đã lên lịch và đúc kết được điều đã học. |
| Mức | User-Goal |
| Actor chính | Người học |
| Tiền điều kiện | Chọn ≥ 1 Task có lịch hôm nay, mọi Task tiền đề đã `COMPLETED`. |
| Đảm bảo tối thiểu | Số phút thực học luôn được lưu; Task chưa xong trở về `TODO`, không phạt. |
| Đảm bảo thành công | Phiên `COMPLETED`; đúc kết (Key Takeaway) hợp lệ được lưu `PENDING_PROVE`; check-in hằng ngày được ghi. |

**Luồng chính**
1. Người học chọn “Bắt đầu phiên học chuẩn” cho Task đã chọn.
2. HT kiểm tra Task không `BLOCKED`.
3. HT tạo phiên `IN_PROGRESS` (`STANDARD`), chuyển Task sang `IN_PROGRESS`, mở không gian học (đồng hồ Pomodoro/Stopwatch, ghi chú nháp).
4. Trong phiên, client gửi tín hiệu duy trì mỗi 60 giây; HT lưu ghi chú nháp tự động.
5. Người học tick các Task đã xong và chọn “Kết thúc”.
6. HT yêu cầu đúc kết và mức tự tin 1–5, nêu rõ tại ô nhập: tối thiểu 30 ký tự và 6 từ khác nhau.
7. Người học nhập đúc kết.
8. HT kiểm tra chống đối phó (BR-EXEC-02).
9. Người học trả lời check-in (đủ thời gian? độ khó? mức tập trung?).
10. HT đóng phiên `COMPLETED`, tính số phút thực học, lưu đúc kết và check-in, đưa Task chưa xong về `TODO` với ngày học giữ nguyên, cập nhật hoạt động học gần nhất của lộ trình.

**Luồng thay thế**
- 5a. Người học dừng sớm: vẫn phải qua bước 6–8. Khi đúc kết hợp lệ, HT phân định trạng thái theo OS-01 — có ≥ 1 Task xong **hoặc** ≥ 50% thời lượng → `PARTIAL_COMPLETED`; ngược lại → `CANCELLED`. Task chưa xong về Backlog.
- 6a. Người học chưa muốn viết đúc kết và chọn “Thoát phiên”: phiên chưa kết thúc và chưa được tính; quay lại trong 5 phút thì học tiếp, quá 5 phút thì xử lý theo UC-EXEC-07.
- 4a. Tải lại trang / mất mạng < 5 phút: HT khôi phục không gian học, đồng hồ tính theo mốc thời gian.
- 4b. Mất tín hiệu > 5 phút: HT xử lý theo UC-EXEC-07. Khi hộp thoại kết thúc đang mở, client vẫn gửi tín hiệu dù đồng hồ đã dừng.

**Luồng ngoại lệ**
- 2a. Task `BLOCKED`: HT vô hiệu nút bắt đầu, nêu Task tiền đề còn thiếu; kết thúc.
- 8a. Đúc kết không đạt (ngắn, gõ rác, chép ≥ 85% đề bài): HT chỉ lý do; quay lại bước 7.

**Business Rules**: BUSR-09, OS-01 · BR-EXEC-02 Đúc kết ≥ 30 ký tự, ≥ 6 từ có nghĩa, không chuỗi lặp, độ trùng với tiêu đề/mô tả Task < 85%.
**Truy vết**: UC-14, FR-SESSION-001..003.

---

## UC-EXEC-05 — Thực hiện phiên học tối thiểu (MVS)

| Mục | Nội dung |
|---|---|
| Mục tiêu | Giữ nhịp học bằng một phiên ngắn 10–15 phút khi Người học ít thời gian hoặc mất động lực. |
| Mức | User-Goal |
| Actor chính | Người học |
| Tiền điều kiện | Như UC-EXEC-04. |
| Đảm bảo thành công | Phiên `MVS` ≥ 10 phút có đúc kết hợp lệ được tính `PARTIAL_COMPLETED` (ngày có mặt hợp lệ cho Plan Adherence và WRLS). |

**Luồng chính**
1. Người học chọn “Bắt đầu nhanh 10 phút”.
2. HT tạo phiên `IN_PROGRESS` với `session_mode = MVS`, đồng hồ 10 phút.
3. Người học học và chọn “Kết thúc”.
4. HT yêu cầu đúc kết và mức tự tin.
5. Người học nhập đúc kết; HT kiểm tra chống đối phó, không đạt thì chỉ lý do và giữ phiên.
6. HT kiểm tra thời gian thực học ≥ 10 phút.
7. HT đóng phiên `PARTIAL_COMPLETED` (hoặc `COMPLETED` nếu đã xong mọi Task), Task chưa xong về Backlog.

**Luồng ngoại lệ**
- 5a. Không viết đúc kết: Người học chỉ có thể “Thoát phiên” như UC-EXEC-04 luồng 6a.
- 6a. Dừng sớm khi dưới 10 phút: HT đóng phiên `CANCELLED`, vẫn lưu đúc kết và số phút.

**Truy vết**: UC-15, FR-SESSION-001, OS-01 (ngoại lệ MVS).

---

## UC-EXEC-06 — Chia nhỏ công việc bằng AI

| Mục | Nội dung |
|---|---|
| Mục tiêu | Tháo nút thắt của Task lớn hoặc Task bị dời nhiều lần bằng các bước nhỏ ≤ 30 phút. |
| Mức | User-Goal — `<<extend>>` UC-EXEC-02 tại `Task bị STALLED`; cũng có thể khởi động trực tiếp với Task ≥ 60 phút. |
| Actor chính | Người học |
| Actor phụ | Nhà cung cấp LLM |
| Tiền điều kiện | Task `TODO`, từ 60 phút, hoặc `STALLED` và từ 30 phút; chưa có bước nhỏ nào đang mở; còn hạn ngạch. |
| Đảm bảo thành công | 2–3 Task con (`parent_task_id` = Task gốc), mỗi Task 15–30 phút, nối tiếp nhau và giữ phụ thuộc cũ; không buổi học nào khác bị dời; không trừ ngân sách dời lịch. |

**Luồng chính**
1. Người học chọn “Chia nhỏ”.
2. HT giữ chỗ hạn ngạch và yêu cầu Nhà cung cấp LLM đề xuất 2–3 bước nhỏ.
3. HT kiểm tra kết quả (số bước, thời lượng 15–30 phút), rút ngắn nếu tổng vượt thời lượng Task, rồi chốt hạn ngạch.
4. HT hiển thị các bước con để Người học xem/sửa.
5. Người học xác nhận.
6. HT tạo Task con, đặt lần lượt vào khung giờ sắp tới của chính Task gốc, nối lại phụ thuộc và ghi nhật ký thay đổi lịch.
7. Phần chưa chia từ 15 phút trở lên ở lại Task gốc với `reschedule_count = 0`; ít hơn 15 phút thì Task gốc chuyển `CANCELLED`.

**Luồng thay thế**
- 6a. Khung giờ của Task gốc không đủ chỗ: các bước còn lại về Backlog.

**Luồng ngoại lệ**
- 1a. Task không đủ điều kiện hoặc đã được chia: HT từ chối (TASK_NOT_SPLITTABLE, TASK_ALREADY_SPLIT), không gọi AI.
- 2a. Hết hạn ngạch: HT đề nghị tự chia thủ công (UC-PLAN-10).
- 3a. AI lỗi, quá 30 giây hoặc kết quả sai lược đồ: HT giải phóng giữ chỗ, báo lỗi (AI_UNAVAILABLE).
- 5a. Người học hủy: không tạo gì; lượt AI của lần gợi ý đã dùng không được hoàn.

**Truy vết**: FR-TASK-001 (Micro-stepping), FR-ADAPT-003.

---

## UC-EXEC-07 — Tự động chốt phiên học bị gián đoạn ⏱

| Mục | Nội dung |
|---|---|
| Mục tiêu | Bảo toàn kết quả học của Người học khi phiên bị bỏ dở do thoát hoặc mất kết nối. |
| Mức | System-Goal |
| Actor thụ hưởng | Người học |
| Trigger | TimeEvent mỗi 60 giây quét phiên `IN_PROGRESS`. |
| Đảm bảo thành công | Phiên mất tín hiệu > 5 phút được đóng tại `last_heartbeat_at` ở trạng thái `CANCELLED`, Task chưa xong về Backlog; phiên đạt OS-01 được gắn `pending_takeaway`. |

**Luồng chính**
1. HT tìm phiên `IN_PROGRESS` có tín hiệu cuối > 5 phút.
2. HT đặt `ended_at = last_heartbeat_at`, tính số phút thực học.
3. HT đóng phiên `CANCELLED` vì chưa có đúc kết, trả Task chưa xong về Backlog.
4. HT gắn `pending_takeaway = TRUE` nếu phiên đạt OS-01 (≥ 1 Task xong, ≥ 50% thời lượng, hoặc MVS ≥ 10 phút).
5. Lần mở không gian học kế tiếp, HT hiển thị “Phiên trước chưa kết thúc” và mời bổ sung đúc kết.
6. Người học nhập đúc kết; HT kiểm tra, xóa cờ, chuyển phiên sang `PARTIAL_COMPLETED` và phát `StudySessionCompletedEvent`.

**Luồng thay thế**
- 4a. Phiên không đạt OS-01: không gắn cờ, không mời bổ sung.
- 6a. Đúc kết không hợp lệ: HT chỉ lý do, giữ `CANCELLED` và cờ.
- 6b. Người học bắt đầu phiên mới: HT xóa cờ, phiên cũ giữ `CANCELLED`.

**Truy vết**: UC-16, FR-SESSION-003, OS-07.

---

## UC-EXEC-08 — Kết nối Google Calendar

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học cho phép FocusFlow đọc thời gian bận và ghi lịch học sang Google Calendar. |
| Mức | User-Goal |
| Actor chính | Người học |
| Actor phụ | Dịch vụ lịch ngoại vi |
| Tiền điều kiện | Đã đăng nhập. |
| Đảm bảo thành công | `CalendarConnection` `ACTIVE`, refresh token mã hóa Fernet; đồng bộ lần đầu được khởi động. |

**Luồng chính**
1. Người học chọn “Kết nối Google Calendar”.
2. HT tạo yêu cầu ủy quyền OAuth (state chống CSRF) và chuyển hướng.
3. Người học đồng ý cấp quyền trên Google.
4. Dịch vụ lịch chuyển hướng về kèm mã ủy quyền.
5. HT đổi mã lấy token, mã hóa và lưu kết nối `ACTIVE`, đăng ký nhận thông báo thay đổi.
6. HT khởi động đồng bộ lần đầu (UC-EXEC-09) và báo kết nối thành công.

**Luồng thay thế**
- 1a. Người học chọn “Ngắt kết nối”: HT thu hồi token, xóa kết nối; lịch vẫn hoạt động không có dữ liệu bận ngoại vi.

**Luồng ngoại lệ**
- 3a. Người học từ chối cấp quyền / state không khớp: HT báo không kết nối được; kết thúc.

**Truy vết**: UC-17, FR-CALENDAR-002.

---

## UC-EXEC-09 — Đồng bộ thời gian bận từ lịch ngoại vi ⏱

| Mục | Nội dung |
|---|---|
| Mục tiêu | Lịch học tính đến lịch bận ngoài đời, và Người học biết khi sự kiện FocusFlow trên lịch ngoài bị đổi giờ hoặc xóa. |
| Mức | System-Goal |
| Actor thụ hưởng | Người học |
| Actor phụ | Dịch vụ lịch ngoại vi |
| Trigger | TimeEvent mỗi 6 giờ **hoặc** thông báo thay đổi (push) từ Google. |
| Đảm bảo tối thiểu | Không sửa lịch học chính thức, Task hay tiến độ. |
| Đảm bảo thành công | Trạng thái đồng bộ của ScheduleBlock và `syncToken` được cập nhật. |

**Luồng chính**
1. HT nhận trigger đồng bộ cho một kết nối `ACTIVE` (push notification phải qua xác thực channel, resource và token).
2. HT yêu cầu Dịch vụ lịch trả các sự kiện thay đổi từ `syncToken` gần nhất, đọc hết các trang.
3. HT đối chiếu từng sự kiện với ScheduleBlock; sự kiện không khớp (sự kiện cá nhân) được bỏ qua.
4. Với sự kiện khớp: đã xóa → đánh dấu `EXTERNAL_DELETED` (giữ nguyên tiến độ); đã đổi giờ → đánh dấu `PENDING_REVIEW`; giờ không đổi → chỉ cập nhật `etag`.
5. HT lưu `syncToken` mới và thời điểm đồng bộ.

**Luồng ngoại lệ**
- 2a. `syncToken` hết hiệu lực: HT đồng bộ lại toàn phần.
- 2b. Quyền OAuth bị thu hồi (`invalid_grant`, phát hiện khi đồng bộ hoặc gia hạn kênh push): HT chuyển kết nối sang `REVOKED` và thông báo Người học; lập lịch vẫn chạy bằng thời gian rảnh nội bộ.
- 2c. Lỗi khác khi đồng bộ định kỳ hoặc gia hạn kênh: HT chuyển kết nối sang `ERROR`.

**Ghi chú**
- Khoảng bận (free/busy) không được lưu ở use case này; HT đọc trực tiếp từ Dịch vụ lịch khi tính năng lực rảnh.
- HT không phát event đổi năng lực rảnh và không tự tạo bản đề xuất. Người học muốn xếp lại lịch thì chọn “Tối ưu lại lịch” (UC-PLAN-04, luồng 1a).
- Đẩy lịch chính thức sang Google diễn ra khi áp dụng đề xuất, không thuộc use case này.

**Business Rules**: BUSR-08 (đồng bộ hai chiều có kiểm soát; thao tác trên lịch ngoài không sửa lộ trình).
**Truy vết**: UC-17, FR-AVAIL-003, FR-CALENDAR-002.

---

## UC-EXEC-10 — Xuất lịch học sang ứng dụng lịch

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học xem lịch học trong ứng dụng lịch quen dùng. |
| Mức | User-Goal |
| Actor chính | Người học |
| Actor phụ | Dịch vụ lịch ngoại vi (ứng dụng lịch đọc WebCal) |
| Tiền điều kiện | Có lịch chính thức. |
| Đảm bảo thành công | Tệp `.ics` được tải về, hoặc URL WebCal bí mật được cấp (chỉ hiện một lần; chỉ lưu SHA-256). |

**Luồng chính**
1. Người học mở trang Đồng bộ lịch và chọn “Tạo liên kết WebCal”.
2. HT sinh token ngẫu nhiên 32 byte, lưu bản băm SHA-256, trả URL đầy đủ một lần.
3. Người học thêm URL vào ứng dụng lịch.
4. Ứng dụng lịch định kỳ gọi URL; HT xác thực token theo bản băm và trả các sự kiện của **Official Schedule** dạng RFC 5545.

**Luồng thay thế**
- 1a. Người học chọn “Tải tệp .ics”: HT tạo tệp từ Official Schedule và trả về để tải.
- 1b. Người học chọn “Đặt lại token”: HT cảnh báo liên kết cũ ngừng hoạt động; khi xác nhận, thu hồi token cũ và cấp token mới (bước 2).

**Luồng ngoại lệ**
- 4a. Token không tồn tại/đã thu hồi: HT trả 404, không trả dữ liệu.

**Business Rules**: BUSR-08 (không xuất Proposal/Backlog; không ghi token vào log), OS-05.
**Truy vết**: UC-18, FR-CALENDAR-001..003.
