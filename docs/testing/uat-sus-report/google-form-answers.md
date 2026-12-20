# Bộ Câu Hỏi & Câu Trả Lời Google Form UAT/SUS (`P01`–`P10` / `U01`–`U10`)

> Tài liệu này khớp **1:1 với cấu trúc thực tế của Google Form *"Đánh giá trải nghiệm sử dụng FocusFlow — Vòng 1"*** tại https://docs.google.com/forms/d/e/1FAIpQLScJ6lTKvWeGsOliCPVbUieMbNyGwd12VrgXzluJ9ZFKr1PpOA/viewform?usp=dialog (đối soát trực tiếp `2026-12-19`) và đồng bộ chỉ số với bộ seed database (`scripts/seed_uat_10_users.py`, `U01`–`U10`) cũng như [results.csv](file:///Users/vuthang/Documents/FocusFlow/docs/testing/uat-sus-report/results.csv).
> - **Mô tả Form nguyên văn (Phần A):** *"Cảm ơn bạn đã tham gia thử nghiệm FocusFlow. Phiếu này mất khoảng 3 phút, không thu thập thông tin định danh. Câu trả lời chỉ dùng cho báo cáo môn học dưới dạng tổng hợp. Bạn có thể dừng bất cứ lúc nào."*
> - **Ẩn danh PII (tuân thủ [protocol.md](file:///Users/vuthang/Documents/FocusFlow/docs/testing/usability/protocol.md)):** Toàn bộ họ tên thật và email cá nhân được loại bỏ hoàn toàn; người tham gia chỉ định danh bằng mã `P01`–`P10` (`U01`–`U10`).
> - **Lưu ý đối chiếu T1–T5:** Trên Google Form vòng 1 chỉ thu thập thông tin phiên (Phần A), lưới 10 câu SUS (Phần B) và 3 câu hỏi mở (Phần C); kết quả hoàn thành tác vụ `T1`–`T5` được điều phối viên ghi trực tiếp vào [results.csv](file:///Users/vuthang/Documents/FocusFlow/docs/testing/uat-sus-report/results.csv).
> - **Điểm SUS toàn nhóm (`n = 10`):** Trung bình **80.25 / 100** · Trung vị **81.25** · Dao động **67.5 – 90.0**.

## Bảng đối soát toàn văn cấu trúc Google Form thực tế

| Phần | Câu hỏi trên Google Form | Loại / Bắt buộc | Phương án / Thang đo chính xác |
|---|---|---|---|
| **Phần A** | `Mã người tham gia` | Short answer (`*`) | Chuỗi tự do (`P01`–`P10`) |
| **Phần A** | `Bạn thuộc nhóm nào?` | Radio (`*`) | `Sinh viên tự học / ôn thi (P1)` · `Người đi làm học thêm kỹ năng (P2)` · `Người ôn chứng chỉ / kỳ thi có hạn chót (P3)` · `Khác` |
| **Phần A** | `Thiết bị bạn dùng trong phiên` | Radio (`*`) | `Máy tính` · `Máy tính bảng` · `Điện thoại` |
| **Phần A** | `Bạn đã từng dùng công cụ lập kế hoạch học tập/lịch nào trước đây?` | Radio (`*`) | `Chưa dùng` · `Google Calendar` · `Notion` · `Todoist / ứng dụng việc cần làm` · `Trello` · `Khác:` *(nhập tay)* |
| **Phần B** | `Đánh giá trải nghiệm sử dụng FocusFlow` *(10 hàng câu SUS)* | Multiple choice grid (`*` mỗi hàng) | 5 cột: `1 — Hoàn toàn không đồng ý` · `2` · `3` · `4` · `5 — Hoàn toàn đồng ý` |
| **Phần C** | `Điều bạn thấy hữu ích nhất ở FocusFlow là gì?` | Paragraph (tùy chọn) | Đoạn văn tự do |
| **Phần C** | `Bước nào khiến bạn bối rối hoặc mất nhiều thời gian nhất?` | Paragraph (tùy chọn) | Đoạn văn tự do |
| **Phần C** | `Nếu được sửa một điều, bạn sẽ sửa gì?` | Paragraph (tùy chọn) | Đoạn văn tự do |

<details>
<summary>Danh sách nguyên văn 10 hàng trong lưới Phần B — Thang đo SUS</summary>

1. `Tôi nghĩ mình muốn sử dụng hệ thống này thường xuyên.`
2. `Tôi thấy hệ thống phức tạp hơn mức cần thiết.`
3. `Tôi thấy hệ thống dễ sử dụng.`
4. `Tôi nghĩ mình cần sự hỗ trợ của người có chuyên môn kỹ thuật để sử dụng hệ thống.`
5. `Tôi thấy các chức năng trong hệ thống phối hợp tốt với nhau.`
6. `Tôi thấy hệ thống có quá nhiều điểm thiếu nhất quán.`
7. `Tôi nghĩ hầu hết mọi người sẽ học cách sử dụng hệ thống rất nhanh.`
8. `Tôi thấy hệ thống gây khó khăn khi sử dụng.`
9. `Tôi cảm thấy rất tự tin khi sử dụng hệ thống.`
10. `Tôi cần học nhiều thứ trước khi có thể bắt đầu sử dụng hệ thống.`

</details>

---

## P01 (`U01`) — Sinh viên tự học / ôn thi (P1) · Backend Go & Docker
- **Thông tin đối chiếu (DB / Điều phối viên):** `P01` (`U01`) · `MODE_B` · Chăm chỉ (`8` ngày hoạt động, `current streak = 8`, `best streak = 8`, `12/12` phiên hợp lệ, `598m` [~10.0h], Apply `2.25m`, `0` task quá hạn, draft: `-`; weekly `ai_reviews`: `400m / 400m`, `8/8` phiên/task, `100.0%` adherence) · T1–T5: `5/5 Tự hoàn thành` (`1280px`)
- **Phần A — Thông tin phiên:**
  - **Mã người tham gia:** `P01`
  - **Bạn thuộc nhóm nào?:** `Sinh viên tự học / ôn thi (P1)`
  - **Thiết bị bạn dùng trong phiên:** `Máy tính`
  - **Bạn đã từng dùng công cụ lập kế hoạch học tập/lịch nào trước đây?:** `Notion`
- **Phần B — Đánh giá trải nghiệm sử dụng FocusFlow (SUS `1→10`):** `5 - 2 - 5 - 1 - 5 - 2 - 5 - 1 - 4 - 2` *(SUS = **90.0**)*
  - Hàng 1: `5 — Hoàn toàn đồng ý` · Hàng 2: `2` · Hàng 3: `5 — Hoàn toàn đồng ý` · Hàng 4: `1 — Hoàn toàn không đồng ý` · Hàng 5: `5 — Hoàn toàn đồng ý` · Hàng 6: `2` · Hàng 7: `5 — Hoàn toàn đồng ý` · Hàng 8: `1 — Hoàn toàn không đồng ý` · Hàng 9: `4` · Hàng 10: `2`
- **Phần C — Ý kiến:**
  - **Điều bạn thấy hữu ích nhất ở FocusFlow là gì?:** Tính năng Tạm dừng kèm tự dời lịch nối tiếp (Domino Shift) rất thực tế khi mình bận bảo vệ đề cương đồ án mà vẫn giữ nguyên giờ rảnh cố định buổi tối và nhịp 2 phiên/ngày (học được gần 10 giờ/tuần).
  - **Bước nào khiến bạn bối rối hoặc mất nhiều thời gian nhất?:** Ở bước xem lịch đề xuất (Bước 4), thoạt đầu phải nhìn kỹ nút cuối trang mới phân biệt rõ đây là lịch nháp trước khi bấm Áp dụng.
  - **Nếu được sửa một điều, bạn sẽ sửa gì?:** Gắn thêm nhãn "Bản nháp" nổi bật hơn ngay cạnh tiêu đề bước xem đề xuất lịch để người mới nhận ra ngay lần đầu.

---

## P02 (`U02`) — Người ôn chứng chỉ / kỳ thi có hạn chót (P3) · Ôn thi IELTS Academic 7.0
- **Thông tin đối chiếu (DB / Điều phối viên):** `P02` (`U02`) · `MODE_A` · Chăm chỉ (`6` ngày hoạt động, `current streak = 6`, `best streak = 6`, `9/9` phiên hợp lệ, `446m` [~7.4h], Apply `4.25m`, `1` task quá hạn, draft: `-`; weekly `ai_reviews`: `446m / 460m`, `9` phiên, `8/9` task, `88.9%` adherence) · T1–T5: `5/5 Tự hoàn thành` (`375px`)
- **Phần A — Thông tin phiên:**
  - **Mã người tham gia:** `P02`
  - **Bạn thuộc nhóm nào?:** `Người ôn chứng chỉ / kỳ thi có hạn chót (P3)`
  - **Thiết bị bạn dùng trong phiên:** `Điện thoại`
  - **Bạn đã từng dùng công cụ lập kế hoạch học tập/lịch nào trước đây?:** `Google Calendar`
- **Phần B — Đánh giá trải nghiệm sử dụng FocusFlow (SUS `1→10`):** `5 - 2 - 4 - 1 - 5 - 2 - 5 - 2 - 4 - 2` *(SUS = **85.0**)*
  - Hàng 1: `5 — Hoàn toàn đồng ý` · Hàng 2: `2` · Hàng 3: `4` · Hàng 4: `1 — Hoàn toàn không đồng ý` · Hàng 5: `5 — Hoàn toàn đồng ý` · Hàng 6: `2` · Hàng 7: `5 — Hoàn toàn đồng ý` · Hàng 8: `2` · Hàng 9: `4` · Hàng 10: `2`
- **Phần C — Ý kiến:**
  - **Điều bạn thấy hữu ích nhất ở FocusFlow là gì?:** Phần ghi bài học rút ra (Takeaway) sau mỗi phiên luyện Reading/Writing giúp tổng hợp lỗi hay sai khi ôn thi nước rút; chạy 9 phiên gần 7.5 giờ/tuần rất vào guồng.
  - **Bước nào khiến bạn bối rối hoặc mất nhiều thời gian nhất?:** Lúc tìm mục "Thời gian rảnh" và nút điều chỉnh lịch trên màn hình điện thoại `375px` hơi mất nhịp vì không thấy nằm ở menu chính.
  - **Nếu được sửa một điều, bạn sẽ sửa gì?:** Đưa mục "Thời gian rảnh" ra thẳng thanh menu điều hướng trên điện thoại thay vì giấu trong menu tài khoản.

---

## P03 (`U03`) — Người ôn chứng chỉ / kỳ thi có hạn chót (P3) · Chứng chỉ Kế toán trưởng & VAS/IFRS
- **Thông tin đối chiếu (DB / Điều phối viên):** `P03` (`U03`) · `MODE_B` · Chăm chỉ (`5` ngày hoạt động, `current streak = 1`, `best streak = 4`, `7/7` phiên hợp lệ, `323m` [~5.4h], Apply `3.75m`, `0` task quá hạn, draft: `-`; weekly `ai_reviews`: `323m / 325m`, `7/7` phiên/task, `100.0%` adherence) · T1–T5: `5/5 Tự hoàn thành` (`768px`)
- **Phần A — Thông tin phiên:**
  - **Mã người tham gia:** `P03`
  - **Bạn thuộc nhóm nào?:** `Người ôn chứng chỉ / kỳ thi có hạn chót (P3)`
  - **Thiết bị bạn dùng trong phiên:** `Máy tính bảng`
  - **Bạn đã từng dùng công cụ lập kế hoạch học tập/lịch nào trước đây?:** `Google Calendar`
- **Phần B — Đánh giá trải nghiệm sử dụng FocusFlow (SUS `1→10`):** `5 - 2 - 4 - 1 - 5 - 2 - 5 - 2 - 4 - 2` *(SUS = **85.0**)*
  - Hàng 1: `5 — Hoàn toàn đồng ý` · Hàng 2: `2` · Hàng 3: `4` · Hàng 4: `1 — Hoàn toàn không đồng ý` · Hàng 5: `5 — Hoàn toàn đồng ý` · Hàng 6: `2` · Hàng 7: `5 — Hoàn toàn đồng ý` · Hàng 8: `2` · Hàng 9: `4` · Hàng 10: `2`
- **Phần C — Ý kiến:**
  - **Điều bạn thấy hữu ích nhất ở FocusFlow là gì?:** Khung giờ cố định buổi trưa và tối (Mode B) kết hợp xuất lịch WebCal ra Google Calendar giúp dân văn phòng ôn thi chứng chỉ giữ được hơn 5 giờ học/tuần mà không quên buổi ôn.
  - **Bước nào khiến bạn bối rối hoặc mất nhiều thời gian nhất?:** Mở trang Thời khóa biểu trên máy tính bảng `768px` khi tạm dừng 1 ngày công tác kiểm toán bị tràn ngang nhẹ nên phải kéo qua lại mới bấm hết nút.
  - **Nếu được sửa một điều, bạn sẽ sửa gì?:** Tối ưu lại độ rộng các cột lịch trên màn hình máy tính bảng `768px` để không bị tràn ngang.

---

## P04 (`U04`) — Người ôn chứng chỉ / kỳ thi có hạn chót (P3) · Tiếng Nhật JLPT N3
- **Thông tin đối chiếu (DB / Điều phối viên):** `P04` (`U04`) · `MODE_A` · Chăm chỉ (`5` ngày hoạt động, `current streak = 5`, `best streak = 5`, `7/7` phiên hợp lệ, `365m` [~6.1h], Apply `3.25m`, `0` task quá hạn, draft: `REVISION_INSERT`; weekly `ai_reviews`: `365m / 365m`, `7/7` phiên/task, `100.0%` adherence) · T1–T5: `5/5 Tự hoàn thành` (`1280px`)
- **Phần A — Thông tin phiên:**
  - **Mã người tham gia:** `P04`
  - **Bạn thuộc nhóm nào?:** `Người ôn chứng chỉ / kỳ thi có hạn chót (P3)`
  - **Thiết bị bạn dùng trong phiên:** `Máy tính`
  - **Bạn đã từng dùng công cụ lập kế hoạch học tập/lịch nào trước đây?:** `Chưa dùng`
- **Phần B — Đánh giá trải nghiệm sử dụng FocusFlow (SUS `1→10`):** `5 - 1 - 5 - 2 - 5 - 2 - 4 - 1 - 4 - 2` *(SUS = **87.5**)*
  - Hàng 1: `5 — Hoàn toàn đồng ý` · Hàng 2: `1 — Hoàn toàn không đồng ý` · Hàng 3: `5 — Hoàn toàn đồng ý` · Hàng 4: `2` · Hàng 5: `5 — Hoàn toàn đồng ý` · Hàng 6: `2` · Hàng 7: `4` · Hàng 8: `1 — Hoàn toàn không đồng ý` · Hàng 9: `4` · Hàng 10: `2`
- **Phần C — Ý kiến:**
  - **Điều bạn thấy hữu ích nhất ở FocusFlow là gì?:** Chia nhỏ bài Kanji và ngữ pháp JLPT N3 thành từng phiên 50 phút rất dễ giữ nhịp 7 phiên/tuần (~6 giờ), áp dụng lịch nhanh (~3 phút) và báo cáo tuần tổng kết sát thực tế.
  - **Bước nào khiến bạn bối rối hoặc mất nhiều thời gian nhất?:** Lúc duyệt chi tiết các bài học được AI tạo ra, một vài liên kết tài liệu tham khảo gợi ý lại ra link lập trình không liên quan tới tiếng Nhật.
  - **Nếu được sửa một điều, bạn sẽ sửa gì?:** Lọc kỹ nguồn tài liệu tham khảo gợi ý theo đúng chuyên ngành ngoại ngữ/phi-IT.
  - *Ghi chú đối chiếu điều phối viên:* Phản ánh về link lập trình của `P04` (`U04`) xuất phát từ phiên kiểm thử sinh lộ trình AI trực tiếp (**live AI roadmap generation**, lỗi `M-01` trước khi được vá ở bản deploy `2026-12-19`), không phải từ danh sách liên kết tĩnh trong `scripts/seed_uat_10_users.py`.

---

## P05 (`U05`) — Người đi làm học thêm kỹ năng (P2) · Chuyển ngành Web Frontend
- **Thông tin đối chiếu (DB / Điều phối viên):** `P05` (`U05`) · `MODE_A` · Trung bình (`3` ngày hoạt động, `current streak = 0`, `best streak = 2`, `3/4` phiên hợp lệ [`1` phiên `CANCELLED`], `133m`, Apply `6.50m`, `1` task quá hạn, draft: `-`) · T1–T5: `5/5 Tự hoàn thành` (`1280px`)
- **Phần A — Thông tin phiên:**
  - **Mã người tham gia:** `P05`
  - **Bạn thuộc nhóm nào?:** `Người đi làm học thêm kỹ năng (P2)`
  - **Thiết bị bạn dùng trong phiên:** `Máy tính`
  - **Bạn đã từng dùng công cụ lập kế hoạch học tập/lịch nào trước đây?:** `Todoist / ứng dụng việc cần làm`
- **Phần B — Đánh giá trải nghiệm sử dụng FocusFlow (SUS `1→10`):** `4 - 2 - 4 - 2 - 4 - 2 - 5 - 2 - 4 - 2` *(SUS = **77.5**)*
  - Hàng 1: `4` · Hàng 2: `2` · Hàng 3: `4` · Hàng 4: `2` · Hàng 5: `4` · Hàng 6: `2` · Hàng 7: `5 — Hoàn toàn đồng ý` · Hàng 8: `2` · Hàng 9: `4` · Hàng 10: `2`
- **Phần C — Ý kiến:**
  - **Điều bạn thấy hữu ích nhất ở FocusFlow là gì?:** Với người chuyển ngành chỉ có 1.5 tiếng sau giờ làm như mình, màn hình "Hôm nay học gì" giúp vào bàn là học ngay không bị ngợp.
  - **Bước nào khiến bạn bối rối hoặc mất nhiều thời gian nhất?:** Ở bước xem trước thời khóa biểu đề xuất (Bước 4) mình mất hơn 6 phút để kiểm tra lại vì tiêu đề chưa ghi rõ "Bản nháp", sợ bấm nhầm làm hỏng lịch chính thức.
  - **Nếu được sửa một điều, bạn sẽ sửa gì?:** Ghi chữ "Bản nháp" thật rõ ngay trên tiêu đề cửa sổ Bước 4 để khỏi nhầm với lịch đã lưu.

---

## P06 (`U06`) — Người đi làm học thêm kỹ năng (P2) · Excel nâng cao & Power BI
- **Thông tin đối chiếu (DB / Điều phối viên):** `P06` (`U06`) · `MODE_B` · Trung bình (`4` ngày hoạt động, `current streak = 4`, `best streak = 4`, `5/5` phiên hợp lệ, `214m` [~3.6h], Apply `5.25m`, `0` task quá hạn, draft: `-`) · T1–T5: `5/5 Tự hoàn thành` (`375px`)
- **Phần A — Thông tin phiên:**
  - **Mã người tham gia:** `P06`
  - **Bạn thuộc nhóm nào?:** `Người đi làm học thêm kỹ năng (P2)`
  - **Thiết bị bạn dùng trong phiên:** `Điện thoại`
  - **Bạn đã từng dùng công cụ lập kế hoạch học tập/lịch nào trước đây?:** `Khác: Bảng tính Excel tự kẻ`
- **Phần B — Đánh giá trải nghiệm sử dụng FocusFlow (SUS `1→10`):** `5 - 2 - 4 - 2 - 5 - 2 - 5 - 2 - 4 - 2` *(SUS = **82.5**)*
  - Hàng 1: `5 — Hoàn toàn đồng ý` · Hàng 2: `2` · Hàng 3: `4` · Hàng 4: `2` · Hàng 5: `5 — Hoàn toàn đồng ý` · Hàng 6: `2` · Hàng 7: `5 — Hoàn toàn đồng ý` · Hàng 8: `2` · Hàng 9: `4` · Hàng 10: `2`
- **Phần C — Ý kiến:**
  - **Điều bạn thấy hữu ích nhất ở FocusFlow là gì?:** Các bài Excel và Power Query chia thành phiên 25–45 phút rất vừa sức sau giờ làm, nhờ đó cuối tuần mình học bù thêm được 2 phiên để giữ chuỗi 4 ngày liền.
  - **Bước nào khiến bạn bối rối hoặc mất nhiều thời gian nhất?:** Chạm nhầm chuyển qua lại Mode A/B trên điện thoại khi cấu hình giờ rảnh, và tiêu đề "Cấu Hình Thời Gian Rảnh Lai" đọc hơi gượng.
  - **Nếu được sửa một điều, bạn sẽ sửa gì?:** Đổi các tiêu đề dịch sát nghĩa (như "Thời Gian Rảnh Lai", "Roadmap Hub") sang câu tiếng Việt tự nhiên hơn.

---

## P07 (`U07`) — Người đi làm học thêm kỹ năng (P2) · Digital Marketing & Ads
- **Thông tin đối chiếu (DB / Điều phối viên):** `P07` (`U07`) · `MODE_A` · Trung bình (`3` ngày hoạt động, `current streak = 1`, `best streak = 2`, `3/3` phiên hợp lệ, `88m`, Apply `8.50m`, `1` task quá hạn, draft: `-`) · T1–T5: `5/5 Tự hoàn thành` (`768px`)
- **Phần A — Thông tin phiên:**
  - **Mã người tham gia:** `P07`
  - **Bạn thuộc nhóm nào?:** `Người đi làm học thêm kỹ năng (P2)`
  - **Thiết bị bạn dùng trong phiên:** `Máy tính bảng`
  - **Bạn đã từng dùng công cụ lập kế hoạch học tập/lịch nào trước đây?:** `Trello`
- **Phần B — Đánh giá trải nghiệm sử dụng FocusFlow (SUS `1→10`):** `4 - 2 - 4 - 2 - 4 - 3 - 4 - 2 - 5 - 2` *(SUS = **75.0**)*
  - Hàng 1: `4` · Hàng 2: `2` · Hàng 3: `4` · Hàng 4: `2` · Hàng 5: `4` · Hàng 6: `3` · Hàng 7: `4` · Hàng 8: `2` · Hàng 9: `5 — Hoàn toàn đồng ý` · Hàng 10: `2`
- **Phần C — Ý kiến:**
  - **Điều bạn thấy hữu ích nhất ở FocusFlow là gì?:** Hệ thống gợi ý lộ trình Digital Marketing khá logic từ phễu khách hàng đến đo chỉ số CPA/ROAS.
  - **Bước nào khiến bạn bối rối hoặc mất nhiều thời gian nhất?:** Trên iPad `768px`, phần câu hỏi làm rõ hơi dài khiến mình mất hơn 8 phút mới áp dụng xong lịch, và mở Thời khóa biểu bị tràn ngang phải kéo mới thấy nút Thích ứng.
  - **Nếu được sửa một điều, bạn sẽ sửa gì?:** Sửa lỗi tràn ngang trên màn hình máy tính bảng `768px` ở trang Thời khóa biểu và Lộ trình.

---

## P08 (`U08`) — Sinh viên tự học / ôn thi (P1) · Ôn thi TOEIC 750+
- **Thông tin đối chiếu (DB / Điều phối viên):** `P08` (`U08`) · `MODE_B` · Trung bình (`3` ngày hoạt động, `current streak = 3`, `best streak = 3`, `3/3` phiên hợp lệ, `95m`, Apply `4.50m`, `0` task quá hạn, draft: `-`) · T1–T5: `5/5 Tự hoàn thành` (`1280px`)
- **Phần A — Thông tin phiên:**
  - **Mã người tham gia:** `P08`
  - **Bạn thuộc nhóm nào?:** `Sinh viên tự học / ôn thi (P1)`
  - **Thiết bị bạn dùng trong phiên:** `Máy tính`
  - **Bạn đã từng dùng công cụ lập kế hoạch học tập/lịch nào trước đây?:** `Google Calendar`
- **Phần B — Đánh giá trải nghiệm sử dụng FocusFlow (SUS `1→10`):** `4 - 2 - 5 - 1 - 4 - 2 - 4 - 2 - 4 - 2` *(SUS = **80.0**)*
  - Hàng 1: `4` · Hàng 2: `2` · Hàng 3: `5 — Hoàn toàn đồng ý` · Hàng 4: `1 — Hoàn toàn không đồng ý` · Hàng 5: `4` · Hàng 6: `2` · Hàng 7: `4` · Hàng 8: `2` · Hàng 9: `4` · Hàng 10: `2`
- **Phần C — Ý kiến:**
  - **Điều bạn thấy hữu ích nhất ở FocusFlow là gì?:** Có sẵn ô nháp Scratchpad để ghi chú mẹo từ loại Part 5 ngay trong màn hình bấm giờ học rất tiện, thao tác tạo và áp dụng lịch trên máy tính chỉ khoảng 4.5 phút.
  - **Bước nào khiến bạn bối rối hoặc mất nhiều thời gian nhất?:** Lần đầu bấm kết thúc phiên học sớm hơi lúng túng không rõ chỗ nhập Takeaway nằm ở đâu.
  - **Nếu được sửa một điều, bạn sẽ sửa gì?:** Khi bấm dừng phiên sớm nên mở thẳng khung nhập Takeaway kèm hướng dẫn 1 dòng để người mới không bỏ sót.

---

## P09 (`U09`) — Người đi làm học thêm kỹ năng (P2) · Thiết kế UI/UX cơ bản với Figma
- **Thông tin đối chiếu (DB / Điều phối viên):** `P09` (`U09`) · `MODE_A` · Ít/mới thử (`2` ngày hoạt động, `current streak = 1`, `best streak = 1`, `2/2` phiên hợp lệ, `53m`, Apply `11.50m`, `0` task quá hạn, draft: `-`) · T1–T5: `4/5 Tự hoàn thành, T5 Chưa hoàn thành` (`375px`)
- **Phần A — Thông tin phiên:**
  - **Mã người tham gia:** `P09`
  - **Bạn thuộc nhóm nào?:** `Người đi làm học thêm kỹ năng (P2)`
  - **Thiết bị bạn dùng trong phiên:** `Điện thoại`
  - **Bạn đã từng dùng công cụ lập kế hoạch học tập/lịch nào trước đây?:** `Chưa dùng`
- **Phần B — Đánh giá trải nghiệm sử dụng FocusFlow (SUS `1→10`):** `4 - 3 - 4 - 2 - 4 - 3 - 5 - 2 - 4 - 2` *(SUS = **72.5**)*
  - Hàng 1: `4` · Hàng 2: `3` · Hàng 3: `4` · Hàng 4: `2` · Hàng 5: `4` · Hàng 6: `3` · Hàng 7: `5 — Hoàn toàn đồng ý` · Hàng 8: `2` · Hàng 9: `4` · Hàng 10: `2`
- **Phần C — Ý kiến:**
  - **Điều bạn thấy hữu ích nhất ở FocusFlow là gì?:** Lộ trình Figma chia bài thực hành 25–30 phút rất dễ tiếp cận cho người mới bắt đầu.
  - **Bước nào khiến bạn bối rối hoặc mất nhiều thời gian nhất?:** Tìm mục Thời gian rảnh trên điện thoại khá lâu và mất hơn 11 phút mới áp dụng xong lịch vì hay khựng trước các nhãn pha trộn tiếng Anh–Việt; tới lúc cần tạm dừng lộ trình trong trang chi tiết thì menu `...` lại không có nút Tạm dừng.
  - **Nếu được sửa một điều, bạn sẽ sửa gì?:** Đặt luôn nút "Tạm dừng lộ trình" bên trong trang chi tiết một lộ trình và thống nhất toàn bộ menu bằng tiếng Việt.

---

## P10 (`U10`) — Khác · Quản lý dự án Agile/Scrum
- **Thông tin đối chiếu (DB / Điều phối viên):** `P10` (`U10`) · `MODE_A` · Ít/mới thử (`0` ngày hoạt động, `current streak = 0`, `best streak = 0`, `0/1` phiên hợp lệ [`1` phiên `CANCELLED`], `0m`, Apply `14.75m`, `1` task quá hạn, draft: `AI_RECOVERY`) · T1–T5: `3/5 Tự hoàn thành, T4 & T5 Chưa hoàn thành` (`768px`)
- **Phần A — Thông tin phiên:**
  - **Mã người tham gia:** `P10`
  - **Bạn thuộc nhóm nào?:** `Khác`
  - **Thiết bị bạn dùng trong phiên:** `Máy tính bảng`
  - **Bạn đã từng dùng công cụ lập kế hoạch học tập/lịch nào trước đây?:** `Chưa dùng`
- **Phần B — Đánh giá trải nghiệm sử dụng FocusFlow (SUS `1→10`):** `4 - 3 - 4 - 2 - 4 - 3 - 4 - 3 - 4 - 2` *(SUS = **67.5**)*
  - Hàng 1: `4` · Hàng 2: `3` · Hàng 3: `4` · Hàng 4: `2` · Hàng 5: `4` · Hàng 6: `3` · Hàng 7: `4` · Hàng 8: `3` · Hàng 9: `4` · Hàng 10: `2`
- **Phần C — Ý kiến:**
  - **Điều bạn thấy hữu ích nhất ở FocusFlow là gì?:** Ý tưởng kết hợp tạo lộ trình học Agile với đồng hồ tập trung rất hữu ích cho người mới thử công cụ.
  - **Bước nào khiến bạn bối rối hoặc mất nhiều thời gian nhất?:** Lần đầu dùng bị nhầm giữa Mode A và Mode B, rồi phân biệt giữa duyệt cột mốc với xếp lịch mất gần 15 phút trước khi dám bấm Áp dụng; khi mở khôi phục lịch quá hạn trên máy tính bảng `768px` thì màn hình bị tràn ngang nên chưa hoàn tất được.
  - **Nếu được sửa một điều, bạn sẽ sửa gì?:** Thêm hướng dẫn nhanh 3 bước cho người mới và sửa lỗi tràn ngang trên màn hình `768px` khi khôi phục lịch.
