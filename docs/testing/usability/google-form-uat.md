# Google Form — Thực nghiệm người dùng FocusFlow (UAT)

Trạng thái: **Vòng 1 đã thu thập đủ 10 phản hồi thật** (`P01`–`P10`, `19/12/2026`), lưu trữ tại `docs/testing/uat-sus-report/Đánh giá trải nghiệm sử dụng FocusFlow — Vòng 1.csv`. **Vòng 2 đã đo ngày 24/12/2026, xem [báo cáo](../../../docs_ute/07_minh_chung/tai_lieu_pdf/summary-vong-2.pdf).** Dán từng mục dưới đây vào Google Forms khi mở biểu mẫu vòng mới; tạo **một form cho mỗi vòng** (tiêu đề ghi "Vòng 1"/"Vòng 2") để không trộn dữ liệu.

Cài đặt form: tắt "Thu thập địa chỉ email"; tắt "Giới hạn 1 câu trả lời" (không bắt đăng nhập Google); bật "Bắt buộc" cho mọi câu trừ phần C. Form **không** hỏi họ tên, email, số điện thoại, MSSV. Mã người tham gia do người điều phối cấp (P01, P02…), không tái sử dụng giữa các vòng.

Phần A và B do **người tham gia** tự điền ngay sau phiên. Kết quả quan sát T1–T5 (success, time_sec, errors) do **người điều phối** ghi vào `results-template.csv`, không lấy từ tự đánh giá trong form.

---

**Tiêu đề:** Đánh giá trải nghiệm sử dụng FocusFlow — Vòng {1|2}

**Mô tả:**
> Cảm ơn bạn đã tham gia thử nghiệm FocusFlow. Phiếu này mất khoảng 3 phút, không thu thập thông tin định danh. Câu trả lời chỉ dùng cho báo cáo môn học dưới dạng tổng hợp. Bạn có thể dừng bất cứ lúc nào.

## Phần A — Thông tin phiên

1. **Mã người tham gia** (do người điều phối cung cấp, ví dụ P03) — *Trả lời ngắn*, kiểm tra hợp lệ: Biểu thức chính quy · Khớp với `^P\d{2}$`, thông báo lỗi "Nhập đúng dạng P01".
2. **Bạn thuộc nhóm nào?** — *Trắc nghiệm*
   - Sinh viên tự học / ôn thi (P1)
   - Người đi làm học thêm kỹ năng (P2)
   - Người ôn chứng chỉ / kỳ thi có hạn chót (P3)
   - Khác
3. **Thiết bị bạn dùng trong phiên** — *Trắc nghiệm*: Máy tính · Máy tính bảng · Điện thoại
4. **Bạn đã từng dùng công cụ lập kế hoạch học tập/lịch nào trước đây?** — *Hộp kiểm*: Chưa dùng · Google Calendar · Notion · Todoist / ứng dụng việc cần làm · Trello · Khác

## Phần B — Thang đo SUS

Mô tả phần:
> Hãy chọn mức độ đồng ý với từng câu dựa trên **toàn bộ trải nghiệm** vừa rồi (không đánh giá riêng từng tính năng). 1 = Hoàn toàn không đồng ý, 5 = Hoàn toàn đồng ý.

Dùng **một câu hỏi dạng "Lưới trắc nghiệm"**: hàng là 10 câu, cột là 1–5, bật "Yêu cầu một câu trả lời trên mỗi hàng", **không** xáo trộn thứ tự hàng.

Cột: `1 — Hoàn toàn không đồng ý` · `2` · `3` · `4` · `5 — Hoàn toàn đồng ý`

Hàng (giữ nguyên thứ tự và chiều câu theo `sus-vi.md`):

1. Tôi nghĩ mình muốn sử dụng hệ thống này thường xuyên.
2. Tôi thấy hệ thống phức tạp hơn mức cần thiết.
3. Tôi thấy hệ thống dễ sử dụng.
4. Tôi nghĩ mình cần sự hỗ trợ của người có chuyên môn kỹ thuật để sử dụng hệ thống.
5. Tôi thấy các chức năng trong hệ thống phối hợp tốt với nhau.
6. Tôi thấy hệ thống có quá nhiều điểm thiếu nhất quán.
7. Tôi nghĩ hầu hết mọi người sẽ học cách sử dụng hệ thống rất nhanh.
8. Tôi thấy hệ thống gây khó khăn khi sử dụng.
9. Tôi cảm thấy rất tự tin khi sử dụng hệ thống.
10. Tôi cần học nhiều thứ trước khi có thể bắt đầu sử dụng hệ thống.

## Phần C — Ý kiến (không bắt buộc)

5. **Điều bạn thấy hữu ích nhất ở FocusFlow là gì?** — *Đoạn*
6. **Bước nào khiến bạn bối rối hoặc mất nhiều thời gian nhất?** — *Đoạn*
7. **Nếu được sửa một điều, bạn sẽ sửa gì?** — *Đoạn*

Thêm dòng nhắc dưới phần C: *"Vui lòng không ghi tên, email hay thông tin cá nhân trong câu trả lời."*

---

## Xuất và ghép dữ liệu

1. Google Forms → Câu trả lời → Liên kết với Trang tính → Tải xuống CSV và lưu bản ẩn danh vào `docs/testing/uat-sus-report/` (Vòng 1 đã lưu tại `docs/testing/uat-sus-report/Đánh giá trải nghiệm sử dụng FocusFlow — Vòng 1.csv`).
2. Kiểm tra không có PII trong phần C trước khi lưu vào repo (giữ nguyên mã `P01..Pnn`).
3. Chép 10 điểm SUS vào `sus_q1..sus_q10` của **mọi dòng T1–T5** của đúng `participant_id` và `round` trong CSV quan sát (Vòng 1 lưu tại `docs/testing/uat-sus-report/results-metrics.csv`; SUS chỉ tính một lần/người/vòng, `compute_metrics.py` kiểm tra điều này).
4. Chạy đối chiếu metric Vòng 1: `python3 scripts/usability/compute_metrics.py docs/testing/uat-sus-report/results-metrics.csv`.
5. Đối chiếu báo cáo tổng hợp tại `docs/testing/uat-sus-report/summary.md` và `docs/testing/uat-sus-report/findings.md` (Vòng 2: `docs_ute/07_minh_chung/tai_lieu_pdf/summary-vong-2.pdf`).
