# Đặc tả Use Case — Phân hệ 5: Thích ứng lịch trình

> Quy ước như `01-account.md`. Hai bất biến xuyên suốt: (1) **Task quá hạn không bao giờ tự bị dời** — chỉ gắn cờ và gửi email (BUSR-06); (2) **Domino Shift không tăng `reschedule_count`** và không trừ ngân sách dời lịch tuần.
> Sơ đồ: `../02-use-case/uc-05-adaptation.puml`

---

## UC-ADAPT-01 — Tạm dừng lộ trình

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học tạm nghỉ một khoảng thời gian mà không làm vỡ thứ tự lộ trình. |
| Mức | User-Goal |
| Actor chính | Người học |
| Tiền điều kiện | Lộ trình `ACTIVE`. |
| Đảm bảo tối thiểu | Nếu dời lịch thất bại, lộ trình giữ `ACTIVE` và lịch cũ. |
| Đảm bảo thành công | `PauseRecord` được tạo; lộ trình `PAUSED`; Task từ ngày bắt đầu tạm dừng được tịnh tiến (Domino Shift) sau ngày kết thúc, giữ thứ tự; không cảnh báo quá hạn trong khoảng dừng. |

**Luồng chính**
1. Người học chọn lộ trình và khoảng tạm dừng [A, B].
2. HT kiểm tra A ≥ hôm nay và B ≥ A.
3. HT chạy Domino Shift: lấy Task chưa xong từ ngày A, giữ thứ tự gốc, bỏ qua [A, B], xếp vào ngày khả dụng tiếp theo (block `is_protected` giữ nguyên).
4. HT thực hiện **UC-PLAN-09 Kiểm định lịch học**.
5. HT lưu trong một giao dịch: `PauseRecord`, lộ trình `PAUSED`, ngày mới của Task, `ScheduleChangeLog` (không tính vào ngân sách, không tăng `reschedule_count`).
6. HT hiển thị lịch mới và ngày hoàn thành dự kiến.

**Luồng thay thế**
- 6a. Lịch mới vượt ngày mục tiêu: HT hiển thị số ngày trễ và 2 hành động: “Tối ưu lại lịch (bản nháp)” (UC-PLAN-04 luồng 1b) / “Tăng giờ rảnh” (UC-ACC-06).

**Luồng ngoại lệ**
- 2a. Khoảng ngày không hợp lệ: HT báo lỗi; quay lại bước 1.
- 4a. Không xếp được do vượt năng lực: HT hủy thao tác, giữ nguyên trạng thái; kết thúc.

**Truy vết**: UC-22, FR-PAUSE-001, FR-PAUSE-002, BUSR-07, đề xuất v1.4 §1.

---

## UC-ADAPT-02 — Tiếp tục lộ trình

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học quay lại học sau khi tạm dừng với lịch được căn chỉnh phù hợp. |
| Mức | User-Goal |
| Actor chính | Người học |
| Trigger | Người học chọn “Tiếp tục” **hoặc** TimeEvent khi hết ngày B (tự động tiếp tục). |
| Tiền điều kiện | Lộ trình `PAUSED`; số lộ trình `ACTIVE` chưa đạt trần gói. |
| Đảm bảo thành công | Lộ trình `ACTIVE`; lịch được dời theo chế độ tiếp tục (sớm / đúng hạn / muộn); cảnh báo quá hạn hoạt động lại. |

**Luồng chính**
1. Người học chọn “Tiếp tục lộ trình”.
2. HT kiểm tra trần lộ trình `ACTIVE`.
3. HT xác định chế độ: trước B → EARLY_RESUME (được kéo sớm, giữ thứ tự); đúng B → ON_TIME_RESUME; sau B → LATE_RESUME (chỉ dời về sau).
4. HT chạy Domino Shift theo chế độ và thực hiện **UC-PLAN-09 Kiểm định lịch học**.
5. HT lưu: lộ trình `ACTIVE`, đóng `PauseRecord`, ngày mới của Task, `ScheduleChangeLog`.
6. HT hiển thị lịch đã căn chỉnh.

**Luồng thay thế**
- 1a. Trigger thời gian (hết B): HT tự thực hiện từ bước 2 với ON_TIME_RESUME và gửi thông báo.

**Luồng ngoại lệ**
- 2a. Đã đạt trần gói: HT từ chối, gợi ý lưu trữ lộ trình khác hoặc nâng cấp; lộ trình giữ `PAUSED`.

**Truy vết**: UC-22, FR-PAUSE-001, FR-PAUSE-002, đề xuất v1.4 §1.

---

## UC-ADAPT-03 — Phục hồi công việc quá hạn bằng AI

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học nhận một kế hoạch phục hồi hợp lý cho các Task quá hạn của một lộ trình. |
| Mức | User-Goal |
| Actor chính | Người học |
| Actor phụ | Nhà cung cấp LLM |
| Tiền điều kiện | Lộ trình `ACTIVE` có Task `OVERDUE`; còn ngân sách dời lịch tuần (3 lượt) hoặc thuộc trường hợp miễn trừ; còn hạn ngạch. |
| Đảm bảo tối thiểu | Lịch chính thức không đổi; ngân sách và `reschedule_count` không đổi cho tới khi Apply. |
| Đảm bảo thành công | `ScheduleProposal(DRAFT, AI_RECOVERY)` cho cửa sổ trượt 7–14 ngày, kèm so sánh cũ/mới, chiến lược, độ trượt hạn chót, ngân sách còn lại. |

**Luồng chính**
1. Người học chọn “Dời lịch hợp lý bằng AI” cho một lộ trình.
2. HT xác định Task quá hạn và chuỗi Task hậu kế bị ảnh hưởng trong cửa sổ 7–14 ngày.
3. Người học tùy chọn nguyên nhân trễ (bận đột xuất / bài khó / mệt).
4. HT giữ chỗ hạn ngạch; Nhà cung cấp LLM đề xuất chiến lược phục hồi (vd. giảm tải ngày, chia nhỏ).
5. Bộ lập lịch tất định xếp lại Task, ưu tiên khung phục hồi (Recovery Window), giữ tối thiểu xáo trộn 48 giờ tới.
6. HT thực hiện **UC-PLAN-09 Kiểm định lịch học**.
7. HT chốt hạn ngạch, lưu `ScheduleProposal(DRAFT)` và hiển thị bảng so sánh.
8. Người học quyết định qua UC-PLAN-05 (Apply trừ 1 lượt ngân sách, tăng `reschedule_count`) hoặc không áp dụng (bản nháp giữ `DRAFT`, lịch không đổi).

**Luồng thay thế**
- 2a. Task `STALLED` trong tập: HT tách riêng, đề nghị can thiệp 3 nhánh (UC-EXEC-02 luồng 1a).

**Luồng ngoại lệ**
- 1a. Hết ngân sách tuần: HT bật chế độ chống trì hoãn, chỉ cho dời thủ công có lý do hoặc phiên MVS; kết thúc.
- 6a. Vi phạm sau 2 lần thử / timeout 60 giây: HT giải phóng giữ chỗ, không lưu bản nháp.

**Business Rules**: BR-ADAPT-01 Task quá hạn: `status ≠ COMPLETED ∧ scheduled_date < hôm nay` (múi giờ Người học) · BR-ADAPT-02 Ngân sách 3 lượt/tuần; miễn trừ khi Domino Shift · BR-ADAPT-03 Ngân sách được đặt lại đầu tuần (theo múi giờ Người học) bởi tiến trình nền.
**Truy vết**: UC-23, FR-ADAPT-001..003.

---

## UC-ADAPT-04 — Khôi phục lộ trình gián đoạn

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học quay lại sau thời gian dài bỏ học mà không bị “ngợp” bởi cảnh báo. |
| Mức | User-Goal |
| Actor chính | Người học |
| Actor phụ | Nhà cung cấp LLM |
| Tiền điều kiện | Lộ trình `ACTIVE` ở điều kiện dẫn xuất `DORMANT` (≥ 7 ngày không có phiên hợp lệ, trừ ngày `PAUSED`). |
| Đảm bảo thành công | Bản nháp tái thiết (`POST_FAILURE_RESET`) được tạo, hoặc lộ trình được lưu trữ có chủ đích; sau khi Apply: xóa cờ `DORMANT`, `reset_ritual_count + 1`. |

**Luồng chính** (Reset Ritual 4 bước)
1. HT hiển thị thông điệp giải tỏa tâm lý thay cho các thẻ quá hạn.
2. Người học chọn nguyên nhân gián đoạn chính (sức khỏe / công việc / kế hoạch quá tải / né tránh).
3. Người học chọn hướng: *Khởi động nhẹ 7 ngày* hoặc *Thu hẹp phạm vi*.
4. HT giữ chỗ hạn ngạch; Nhà cung cấp LLM đề xuất kế hoạch theo hướng đã chọn; bộ lập lịch tất định xếp lịch.
5. HT thực hiện **UC-PLAN-09 Kiểm định lịch học**, lưu `ScheduleProposal(DRAFT)` và hiển thị.
6. Người học áp dụng qua UC-PLAN-05; HT xóa cờ `DORMANT`, tăng `reset_ritual_count`.

**Luồng thay thế**
- 3a. Người học chọn *Lưu trữ có chủ đích*: thực hiện luồng lưu trữ của UC-PLAN-08; kết thúc.

**Luồng ngoại lệ**
- 4a. AI lỗi/hết hạn ngạch: HT giải phóng giữ chỗ, đề nghị dời thủ công (UC-EXEC-02) hoặc thử lại.

**Truy vết**: UC-24, FR-ADAPT-003, §6.1 (DORMANT).

---

## UC-ADAPT-05 — Cảnh báo công việc quá hạn ⏱

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học được nhắc khi có Task quá hạn hoặc lộ trình bị gián đoạn, mà lịch không tự thay đổi. |
| Mức | System-Goal |
| Actor thụ hưởng | Người học |
| Actor phụ | Dịch vụ email |
| Trigger | TimeEvent 00:05 hằng ngày theo múi giờ của từng Người học. |
| Đảm bảo thành công | Task quá hạn được gắn cờ dẫn xuất `OVERDUE`, `scheduled_date` giữ nguyên; email + thông báo trong ứng dụng được gửi (nếu Người học bật); lộ trình `PAUSED` không bị cảnh báo. |

**Luồng chính**
1. HT chọn Người học vừa qua mốc 00:05 theo múi giờ của họ.
2. HT tìm Task `status ≠ COMPLETED ∧ scheduled_date < hôm nay` thuộc lộ trình `ACTIVE`.
3. HT xác định thêm lộ trình `DORMANT`.
4. HT kiểm tra tùy chọn nhận email của Người học.
5. HT yêu cầu Dịch vụ email gửi danh sách Task quá hạn / cảnh báo gián đoạn và tạo thông báo trong ứng dụng.
6. HT ghi nhận đã gửi (lũy đẳng theo ngày).

**Luồng thay thế**
- 2a. Không có Task quá hạn: kết thúc, không gửi gì.
- 4a. Người học tắt email: chỉ tạo thông báo trong ứng dụng.

**Luồng ngoại lệ**
- 5a. Dịch vụ email lỗi: HT thử lại theo backoff; không ảnh hưởng dữ liệu lịch.

**Truy vết**: UC-25, FR-ADAPT-001, BUSR-06.

---

## UC-ADAPT-06 — Tổng hợp hồ sơ thói quen học tập ⏱

| Mục | Nội dung |
|---|---|
| Mục tiêu | Learner Model luôn phản ánh đúng thói quen thực tế để cá nhân hóa các lần lập lịch sau. |
| Mức | System-Goal |
| Actor thụ hưởng | Người học |
| Trigger | TimeEvent hằng ngày (00:15) và các sự kiện học tập (phiên học, Prove, đánh giá tuần). |
| Đảm bảo thành công | `LearnerProfile` (thời lượng tập trung tối ưu, khung giờ năng suất, hệ số lệch ước lượng, tỷ lệ hoàn thành tuần) và các mục bộ nhớ `OBSERVED/INFERRED` được cập nhật với bằng chứng và độ tin cậy. |

**Luồng chính**
1. HT thu thập tín hiệu (phiên học, check-in, Prove, đánh giá tuần) của từng Người học.
2. HT tính 4 chỉ số khi đủ cỡ mẫu tối thiểu.
3. HT chấm bằng chứng, giải quyết xung đột: suy luận không ghi đè khai báo `EXPLICIT`, không dùng mục bị Người học từ chối.
4. HT cập nhật nguyên tử hồ sơ và mục bộ nhớ.

**Luồng thay thế**
- 2a. Chưa đủ cỡ mẫu: giữ giá trị Cold Start, không suy luận.

**Truy vết**: UC-25, FR-PROFILE-001.
