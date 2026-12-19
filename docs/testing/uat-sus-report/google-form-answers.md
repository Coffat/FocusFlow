# Bộ Câu Hỏi & Câu Trả Lời Google Form UAT/SUS (U01–U10)

> Tài liệu này khớp **1:1 với 20 câu hỏi (`Q1`–`Q20`)** trên Google Form *"FocusFlow – Khảo sát sau trải nghiệm"* và đồng bộ với bộ dữ liệu seed chuẩn hóa trong database (`scripts/seed_uat_10_users.py`, `U01`–`U10`) cũng như [results.csv](file:///Users/vuthang/Documents/FocusFlow/docs/testing/uat-sus-report/results.csv).
> - **URL Form gốc (đối soát trực tiếp `2026-12-18`):** https://docs.google.com/forms/d/e/1FAIpQLScJ6lTKvWeGsOliCPVbUieMbNyGwd12VrgXzluJ9ZFKr1PpOA/viewform (1 trang duy nhất, 20 câu hỏi; `Q3` và `Q4` đang bật bắt buộc `*`, các câu còn lại tùy chọn).
> - **Mô tả Form nguyên văn:** *"Cảm ơn bạn đã dùng thử FocusFlow! Hãy nghĩ về buổi vừa rồi khi trả lời. Với từng việc từ T1 đến T5, hãy chọn kết quả sát nhất. Nếu đã thử nhưng chưa làm xong, chọn “Chưa hoàn thành”. Nếu chưa bắt đầu, chọn “Chưa thử”. Với 10 nhận định tiếp theo, hãy đánh giá trải nghiệm chung từ 1 (hoàn toàn không đồng ý) đến 5 (hoàn toàn đồng ý)."*
> - **Ẩn danh PII (tuân thủ [protocol.md](file:///Users/vuthang/Documents/FocusFlow/docs/testing/usability/protocol.md)):** Toàn bộ họ tên thật và email cá nhân đã được loại bỏ hoàn toàn; người tham gia chỉ được định danh bằng mã ẩn danh `P01`–`P10` (`U01`–`U10`), nhóm người học và mục tiêu/lĩnh vực học tập.
> - Thang điểm SUS (`Q10`–`Q19`): **1** Hoàn toàn không đồng ý → **5** Hoàn toàn đồng ý (theo thứ tự [sus-vi.md](file:///Users/vuthang/Documents/FocusFlow/docs/testing/usability/sus-vi.md)).
> - Điểm SUS toàn nhóm (`n = 10`): **80.25** (trung vị **81.25**, dao động **67.5 – 90.0**).

## Bảng đối soát toàn văn 20 câu hỏi gốc (`Q1`–`Q20`)

| Mã | Toàn văn câu hỏi trên Google Form thật | Loại / Bắt buộc | Phương án / Thang đo chính xác |
|---|---|---|---|
| **Q1** | `Bạn được người hướng dẫn cấp mã tham gia nào? Chỉ nhập mã, ví dụ P01.` | Short answer | Chuỗi tự do (`P01`–`P10`) |
| **Q2** | `Nhóm nào phù hợp nhất với bạn hiện nay?` | Radio | `Sinh viên khối ngành kỹ thuật` · `Sinh viên khối kinh tế/ngoại ngữ` · `Nhân viên văn phòng` · `Người chuyển ngành` · `Khác` |
| **Q3** | `Trong buổi thử, cửa sổ trình duyệt của bạn rộng bao nhiêu? Nếu chưa rõ, bạn có thể hỏi người hướng dẫn.` | Radio (`*`) | `375px` · `768px` · `1280px` |
| **Q4** | `Bạn tham gia vòng thử nào? Nếu chưa rõ, bạn có thể hỏi người hướng dẫn.` | Radio (`*`) | `Round 1` · `Round 2` |
| **Q5** | `T1. Bạn có tạo được tài khoản và lưu được giờ rảnh cho tuần tới không?` | Radio | `Tự hoàn thành` · `Cần trợ giúp` · `Chưa hoàn thành` · `Chưa thử` |
| **Q6** | `T2. Bạn có tạo được mục tiêu học và duyệt được các chặng của lộ trình đề xuất không?` | Radio | `Tự hoàn thành` · `Cần trợ giúp` · `Chưa hoàn thành` · `Chưa thử` |
| **Q7** | `T3. Bạn có xem được lịch nháp, áp dụng lịch và tìm thấy lịch chính thức sau khi tải lại trang không?` | Radio | `Tự hoàn thành` · `Cần trợ giúp` · `Chưa hoàn thành` · `Chưa thử` |
| **Q8** | `T4. Bạn có bắt đầu được buổi học, ghi lại điều vừa học và lưu được buổi học khi kết thúc không?` | Radio | `Tự hoàn thành` · `Cần trợ giúp` · `Chưa hoàn thành` · `Chưa thử` |
| **Q9** | `T5. Khi bận đột xuất, bạn có điều chỉnh được kế hoạch học không? Bạn có thể tạm dừng rồi tiếp tục lộ trình, hoặc khôi phục kế hoạch nếu có việc học quá hạn.` | Radio | `Tự hoàn thành` · `Cần trợ giúp` · `Chưa hoàn thành` · `Chưa thử` |
| **Q10** | `Tôi nghĩ mình muốn sử dụng hệ thống này thường xuyên.` | Linear scale | `1` (`Hoàn toàn không đồng ý`) → `5` (`Hoàn toàn đồng ý`) |
| **Q11** | `Tôi thấy hệ thống phức tạp hơn mức cần thiết.` | Linear scale | `1` (`Hoàn toàn không đồng ý`) → `5` (`Hoàn toàn đồng ý`) |
| **Q12** | `Tôi thấy hệ thống dễ sử dụng.` | Linear scale | `1` (`Hoàn toàn không đồng ý`) → `5` (`Hoàn toàn đồng ý`) |
| **Q13** | `Tôi nghĩ mình cần sự hỗ trợ của người có chuyên môn kỹ thuật để sử dụng hệ thống.` | Linear scale | `1` (`Hoàn toàn không đồng ý`) → `5` (`Hoàn toàn đồng ý`) |
| **Q14** | `Tôi thấy các chức năng trong hệ thống phối hợp tốt với nhau.` | Linear scale | `1` (`Hoàn toàn không đồng ý`) → `5` (`Hoàn toàn đồng ý`) |
| **Q15** | `Tôi thấy hệ thống có quá nhiều điểm thiếu nhất quán.` | Linear scale | `1` (`Hoàn toàn không đồng ý`) → `5` (`Hoàn toàn đồng ý`) |
| **Q16** | `Tôi nghĩ hầu hết mọi người sẽ học cách sử dụng hệ thống rất nhanh.` | Linear scale | `1` (`Hoàn toàn không đồng ý`) → `5` (`Hoàn toàn đồng ý`) |
| **Q17** | `Tôi thấy hệ thống gây khó khăn khi sử dụng.` | Linear scale | `1` (`Hoàn toàn không đồng ý`) → `5` (`Hoàn toàn đồng ý`) |
| **Q18** | `Tôi cảm thấy rất tự tin khi sử dụng hệ thống.` | Linear scale | `1` (`Hoàn toàn không đồng ý`) → `5` (`Hoàn toàn đồng ý`) |
| **Q19** | `Tôi cần học nhiều thứ trước khi có thể bắt đầu sử dụng hệ thống.` | Linear scale | `1` (`Hoàn toàn không đồng ý`) → `5` (`Hoàn toàn đồng ý`) |
| **Q20** | `Bạn muốn chia sẻ thêm điều gì về FocusFlow? Bạn có thể kể lại một bước dễ làm, một chỗ bị vướng hoặc một điều muốn thay đổi.` | Paragraph | Đoạn văn tự do (không bắt buộc) |

---

## P01 (`U01`) — Sinh viên khối ngành kỹ thuật · Backend Go & Docker
- **Thông tin đối chiếu (DB / Điều phối viên):** `P01` (`U01`) · `MODE_B` · Apply `2.25m` · Chăm chỉ (`8` ngày hoạt động, `current streak = 8`, `best streak = 8`, `12/12` phiên hợp lệ, `598m` hợp lệ [~10.0h], `0` task quá hạn, draft: `-`; weekly `ai_reviews`: `400m / 400m`, `8/8` phiên/task, `100.0%` adherence) · Ngày thử: `2026-12-10` · Mục tiêu: *Backend Go & Docker* (IT #1)
- **Q1. Mã người tham gia ẩn danh:** `P01`
- **Q2. Nhóm người học:** `Sinh viên khối ngành kỹ thuật`
- **Q3. Thiết bị / Viewport:** `1280px`
- **Q4. Vòng kiểm thử:** `Round 1`
- **Q5. Kết quả T1 (tạo tài khoản & lưu giờ rảnh):** `Tự hoàn thành` *(148 giây · 0 lỗi — cấu hình Mode B 19:45–22:15)*
- **Q6. Kết quả T2 (duyệt lộ trình):** `Tự hoàn thành` *(214 giây · 0 lỗi — đọc 2 cột mốc Backend Go & Docker)*
- **Q7. Kết quả T3 (áp dụng lịch):** `Tự hoàn thành` *(96 giây · 0 lỗi — nhận biết bản nháp và bấm Áp dụng nhanh, chỉ mất 2.25m từ lúc tạo mục tiêu)*
- **Q8. Kết quả T4 (kết thúc phiên & ghi takeaway):** `Tự hoàn thành` *(162 giây · 0 lỗi — Pomodoro 50p, takeaway Go modules)*
- **Q9. Kết quả T5 (xử lý khi bận đột xuất):** `Tự hoàn thành` *(135 giây · 0 lỗi — Pause lộ trình Docker 2 ngày, Domino Shift đẩy lịch hợp lý)*
- **Q10–Q19. Điểm SUS (theo đúng thứ tự câu 1→10):** `5 - 2 - 5 - 1 - 5 - 2 - 5 - 1 - 4 - 2` *(SUS = **90.0**)*
  - Q10 (Muốn dùng thường xuyên): `5`
  - Q11 (Phức tạp hơn cần thiết): `2`
  - Q12 (Dễ sử dụng): `5`
  - Q13 (Cần hỗ trợ kỹ thuật): `1`
  - Q14 (Chức năng phối hợp tốt): `5`
  - Q15 (Quá nhiều thiếu nhất quán): `2`
  - Q16 (Học cách dùng nhanh): `5`
  - Q17 (Gây khó khăn khi dùng): `1`
  - Q18 (Tự tin khi dùng): `4`
  - Q19 (Cần học nhiều trước khi dùng): `2`
- **Q20. Ý kiến đóng góp khác:**
  > Luồng từ tạo mục tiêu đến áp dụng lịch rất mượt (chỉ mất hơn 2 phút), kể cả những ngày mình học liền 2 phiên buổi tối cho Backend Go & Docker vẫn giữ đủ chuỗi 8 ngày không bị ngợp. Tính năng Tạm dừng kèm tự dời lịch nối tiếp (Domino Shift) rất thực tế khi mình bận bảo vệ đề cương đồ án mà không làm rối giờ rảnh cố định. Nếu ở bước xem lịch đề xuất gắn thêm nhãn "Bản nháp" nổi bật hơn ngay cạnh tiêu đề thì người mới sẽ dễ phân biệt ngay lần đầu.

---

## P02 (`U02`) — Sinh viên khối kinh tế/ngoại ngữ · Ôn thi IELTS Academic 7.0
- **Thông tin đối chiếu (DB / Điều phối viên):** `P02` (`U02`) · `MODE_A` · Apply `4.25m` · Chăm chỉ (`6` ngày hoạt động, `current streak = 6`, `best streak = 6`, `9/9` phiên hợp lệ, `446m` hợp lệ [~7.4h], `1` task quá hạn, draft: `-`; weekly `ai_reviews`: `446m / 460m`, `9` phiên, `8/9` task [`1` quá hạn], `88.9%` adherence) · Ngày thử: `2026-12-10` · Mục tiêu: *Ôn thi IELTS Academic 7.0*
- **Q1. Mã người tham gia ẩn danh:** `P02`
- **Q2. Nhóm người học:** `Sinh viên khối kinh tế/ngoại ngữ`
- **Q3. Thiết bị / Viewport:** `375px`
- **Q4. Vòng kiểm thử:** `Round 1`
- **Q5. Kết quả T1:** `Tự hoàn thành` *(194 giây · 1 lỗi — menu mobile 375px chưa có mục Thời gian rảnh trực tiếp, phải mở menu tài khoản)*
- **Q6. Kết quả T2:** `Tự hoàn thành` *(248 giây · 0 lỗi — tạo mục tiêu IELTS 7.0, duyệt Reading & Writing)*
- **Q7. Kết quả T3:** `Tự hoàn thành` *(118 giây · 0 lỗi — bấm Áp dụng lịch tuần đầu)*
- **Q8. Kết quả T4:** `Tự hoàn thành` *(176 giây · 0 lỗi — phiên 45p, takeaway False/Not Given)*
- **Q9. Kết quả T5:** `Tự hoàn thành` *(184 giây · 1 lỗi — loay hoay tìm nút điều chỉnh trên điện thoại trước khi chạy AI Replan)*
- **Q10–Q19. Điểm SUS (1→10):** `5 - 2 - 4 - 1 - 5 - 2 - 5 - 2 - 4 - 2` *(SUS = **85.0**)*
  - Q10: `5` · Q11: `2` · Q12: `4` · Q13: `1` · Q14: `5` · Q15: `2` · Q16: `5` · Q17: `2` · Q18: `4` · Q19: `2`
- **Q20. Ý kiến đóng góp khác:**
  > Trong tuần chạy nước rút ôn IELTS (gần 7.5 tiếng / 9 phiên), mình chốt lịch khá nhanh (khoảng 4 phút) và thích nhất phần ghi bài học rút ra sau mỗi phiên luyện Reading/Writing giúp tổng hợp lỗi hay sai. Tuy nhiên trên điện thoại 375px nên đưa mục "Thời gian rảnh" ra thẳng thanh menu chính để không phải bấm tìm trong menu tài khoản.

---

## P03 (`U03`) — Nhân viên văn phòng · Chứng chỉ Kế toán trưởng & VAS/IFRS
- **Thông tin đối chiếu (DB / Điều phối viên):** `P03` (`U03`) · `MODE_B` · Apply `3.75m` · Chăm chỉ (`5` ngày hoạt động, `current streak = 1`, `best streak = 4`, `7/7` phiên hợp lệ, `323m` hợp lệ [~5.4h], `0` task quá hạn, draft: `-`; weekly `ai_reviews`: `323m / 325m`, `7/7` phiên/task, `100.0%` adherence) · Ngày thử: `2026-12-11` · Mục tiêu: *Chứng chỉ Kế toán trưởng & VAS/IFRS*
- **Q1. Mã người tham gia ẩn danh:** `P03`
- **Q2. Nhóm người học:** `Nhân viên văn phòng`
- **Q3. Thiết bị / Viewport:** `768px`
- **Q4. Vòng kiểm thử:** `Round 1`
- **Q5. Kết quả T1:** `Tự hoàn thành` *(165 giây · 0 lỗi — Mode B trưa+tối kèm xuất WebCal .ics)*
- **Q6. Kết quả T2:** `Tự hoàn thành` *(226 giây · 0 lỗi — duyệt chuyên đề VAS 14 & Thuế hoãn lại)*
- **Q7. Kết quả T3:** `Tự hoàn thành` *(112 giây · 0 lỗi — áp dụng lịch giờ trưa)*
- **Q8. Kết quả T4:** `Tự hoàn thành` *(154 giây · 0 lỗi — phiên 45p, takeaway TK 521 vs TK 635)*
- **Q9. Kết quả T5:** `Tự hoàn thành` *(159 giây · 1 lỗi — tạm dừng 1 ngày công tác kiểm toán thành công, bảng lịch trên tablet 768px hơi tràn ngang)*
- **Q10–Q19. Điểm SUS (1→10):** `5 - 2 - 4 - 1 - 5 - 2 - 5 - 2 - 4 - 2` *(SUS = **85.0**)*
  - Q10: `5` · Q11: `2` · Q12: `4` · Q13: `1` · Q14: `5` · Q15: `2` · Q16: `5` · Q17: `2` · Q18: `4` · Q19: `2`
- **Q20. Ý kiến đóng góp khác:**
  > Lên lịch và áp dụng chỉ mất gần 4 phút; việc ghép 2 khung cố định buổi trưa và buổi tối kết hợp đồng bộ WebCal ra Google Calendar giúp dân văn phòng bận rộn như mình hoàn thành trọn 7/7 phiên tuần này. Chỉ góp ý nhỏ là màn hình máy tính bảng 768px ở trang Thời khóa biểu hơi bị tràn ngang nhẹ cần tối ưu lại độ rộng cột.

---

## P04 (`U04`) — Sinh viên khối kinh tế/ngoại ngữ · Tiếng Nhật JLPT N3
- **Thông tin đối chiếu (DB / Điều phối viên):** `P04` (`U04`) · `MODE_A` · Apply `3.25m` · Chăm chỉ (`5` ngày hoạt động, `current streak = 5`, `best streak = 5`, `7/7` phiên hợp lệ, `365m` hợp lệ [~6.1h], `0` task quá hạn, draft: `REVISION_INSERT`; weekly `ai_reviews`: `365m / 365m`, `7/7` phiên/task, `100.0%` adherence) · Ngày thử: `2026-12-11` · Mục tiêu: *Tiếng Nhật JLPT N3*
- **Q1. Mã người tham gia ẩn danh:** `P04`
- **Q2. Nhóm người học:** `Sinh viên khối kinh tế/ngoại ngữ`
- **Q3. Thiết bị / Viewport:** `1280px`
- **Q4. Vòng kiểm thử:** `Round 1`
- **Q5. Kết quả T1:** `Tự hoàn thành` *(141 giây · 0 lỗi — cấu hình Mode A buổi tối)*
- **Q6. Kết quả T2:** `Tự hoàn thành` *(205 giây · 0 lỗi — duyệt cụm ngữ pháp N3 & Kanji)*
- **Q7. Kết quả T3:** `Tự hoàn thành` *(102 giây · 0 lỗi — áp dụng lịch tuần đầu)*
- **Q8. Kết quả T4:** `Tự hoàn thành` *(149 giây · 0 lỗi — phiên 50p, takeaway mẫu 〜わけにはいかない)*
- **Q9. Kết quả T5:** `Tự hoàn thành` *(144 giây · 0 lỗi — tạo bản nháp chèn lịch ôn tập ở trạng thái DRAFT)*
- **Q10–Q19. Điểm SUS (1→10):** `5 - 1 - 5 - 2 - 5 - 2 - 4 - 1 - 4 - 2` *(SUS = **87.5**)*
  - Q10: `5` · Q11: `1` · Q12: `5` · Q13: `2` · Q14: `5` · Q15: `2` · Q16: `4` · Q17: `1` · Q18: `4` · Q19: `2`
- **Q20. Ý kiến đóng góp khác:**
  > Tạo mục tiêu đến lúc áp dụng lịch chỉ hơn 3 phút; chia nhỏ bài Kanji và ngữ pháp JLPT N3 thành từng phiên 50 phút (có ngày học 2 phiên vẫn giữ nhịp đều) giúp mình hoàn thành trọn 7/7 phiên và báo cáo tuần tổng kết sát thực tế. Đôi chỗ tài liệu tham khảo gợi ý vẫn còn dính link lập trình không liên quan tới tiếng Nhật nên nếu lọc kỹ theo ngành học sẽ chuẩn hơn nhiều.
  - *Ghi chú đối chiếu điều phối viên:* Phản ánh về link lập trình trong Q20 của `P04` (`U04`) xuất phát từ phiên kiểm thử sinh lộ trình AI trực tiếp (**live AI roadmap generation**, lỗi `M-01` trước khi áp dụng bản sửa `M-01`), không phải từ danh sách liên kết tĩnh của các task đã seed trong `scripts/seed_uat_10_users.py`.

---

## P05 (`U05`) — Người chuyển ngành · Chuyển ngành Web Frontend
- **Thông tin đối chiếu (DB / Điều phối viên):** `P05` (`U05`) · `MODE_A` · Apply `6.50m` · Trung bình (`3` ngày hoạt động, `current streak = 0`, `best streak = 2`, `3/4` phiên hợp lệ [`1` phiên `CANCELLED`], `133m` hợp lệ, `1` task quá hạn, draft: `-`) · Ngày thử: `2026-12-12` · Mục tiêu: *Chuyển ngành Web Frontend* (IT #2)
- **Q1. Mã người tham gia ẩn danh:** `P05`
- **Q2. Nhóm người học:** `Người chuyển ngành`
- **Q3. Thiết bị / Viewport:** `1280px`
- **Q4. Vòng kiểm thử:** `Round 1`
- **Q5. Kết quả T1:** `Tự hoàn thành` *(172 giây · 0 lỗi — Mode A 1.5h/tối)*
- **Q6. Kết quả T2:** `Tự hoàn thành` *(238 giây · 0 lỗi — lộ trình HTML Semantic & CSS Grid)*
- **Q7. Kết quả T3:** `Tự hoàn thành` *(124 giây · 1 lỗi — phân vân ở dialog Bước 4 do thiếu badge Bản nháp khiến tổng thời gian chốt lịch kéo dài ~6.50m, sau đó tự bấm Áp dụng)*
- **Q8. Kết quả T4:** `Tự hoàn thành` *(168 giây · 0 lỗi — phiên 45p, takeaway HTML semantic)*
- **Q9. Kết quả T5:** `Tự hoàn thành` *(164 giây · 0 lỗi — tạm dừng 1 ngày tăng ca xưởng, Domino Shift giữ nguyên giờ rảnh)*
- **Q10–Q19. Điểm SUS (1→10):** `4 - 2 - 4 - 2 - 4 - 2 - 5 - 2 - 4 - 2` *(SUS = **77.5**)*
  - Q10: `4` · Q11: `2` · Q12: `4` · Q13: `2` · Q14: `4` · Q15: `2` · Q16: `5` · Q17: `2` · Q18: `4` · Q19: `2`
- **Q20. Ý kiến đóng góp khác:**
  > Với người chuyển ngành chỉ có 1.5 tiếng sau giờ làm như mình, màn hình "Hôm nay học gì" giúp vào bàn là học ngay không bị ngợp, dù có hôm tăng ca phải hủy giữa chừng một phiên. Ở bước xem trước thời khóa biểu đề xuất mình phân vân mất hơn 6 phút vì chưa ghi rõ trạng thái "Bản nháp" ngay tiêu đề nên sợ nhầm với lịch đã lưu.

---

## P06 (`U06`) — Nhân viên văn phòng · Excel nâng cao & Power BI
- **Thông tin đối chiếu (DB / Điều phối viên):** `P06` (`U06`) · `MODE_B` · Apply `5.25m` · Trung bình (`4` ngày hoạt động, `current streak = 4`, `best streak = 4`, `5/5` phiên hợp lệ, `214m` hợp lệ [~3.6h], `0` task quá hạn, draft: `-`) · Ngày thử: `2026-12-12` · Mục tiêu: *Excel nâng cao & Power BI*
- **Q1. Mã người tham gia ẩn danh:** `P06`
- **Q2. Nhóm người học:** `Nhân viên văn phòng`
- **Q3. Thiết bị / Viewport:** `375px`
- **Q4. Vòng kiểm thử:** `Round 1`
- **Q5. Kết quả T1:** `Tự hoàn thành` *(208 giây · 1 lỗi — chạm nhầm chuyển đổi Mode A/B trên điện thoại rồi lưu lại đúng Mode B)*
- **Q6. Kết quả T2:** `Tự hoàn thành` *(256 giây · 0 lỗi — lộ trình XLOOKUP & Power Query)*
- **Q7. Kết quả T3:** `Tự hoàn thành` *(131 giây · 0 lỗi — áp dụng lịch tối 2-4-6)*
- **Q8. Kết quả T4:** `Tự hoàn thành` *(182 giây · 0 lỗi — phiên 25p, takeaway XLOOKUP)*
- **Q9. Kết quả T5:** `Tự hoàn thành` *(171 giây · 0 lỗi — kiểm tra drawer Thích ứng)*
- **Q10–Q19. Điểm SUS (1→10):** `5 - 2 - 4 - 2 - 5 - 2 - 5 - 2 - 4 - 2` *(SUS = **82.5**)*
  - Q10: `5` · Q11: `2` · Q12: `4` · Q13: `2` · Q14: `5` · Q15: `2` · Q16: `5` · Q17: `2` · Q18: `4` · Q19: `2`
- **Q20. Ý kiến đóng góp khác:**
  > Giao diện gọn, chốt lịch tầm 5 phút là vào học ngay; các bài học Excel và Power Query chia phiên 25–45 phút rất vừa sức buổi tối sau giờ làm và dễ học bù cuối tuần để giữ chuỗi 4 ngày liền (5/5 phiên). Tiêu đề "Cấu Hình Thời Gian Rảnh Lai" đọc hơi gượng nên đổi sang câu tiếng Việt tự nhiên hơn.

---

## P07 (`U07`) — Nhân viên văn phòng · Digital Marketing & Ads
- **Thông tin đối chiếu (DB / Điều phối viên):** `P07` (`U07`) · `MODE_A` · Apply `8.50m` · Trung bình (`3` ngày hoạt động, `current streak = 1`, `best streak = 2`, `3/3` phiên hợp lệ, `88m` hợp lệ, `1` task quá hạn, draft: `-`) · Ngày thử: `2026-12-13` · Mục tiêu: *Digital Marketing & Ads*
- **Q1. Mã người tham gia ẩn danh:** `P07`
- **Q2. Nhóm người học:** `Nhân viên văn phòng`
- **Q3. Thiết bị / Viewport:** `768px`
- **Q4. Vòng kiểm thử:** `Round 1`
- **Q5. Kết quả T1:** `Tự hoàn thành` *(186 giây · 0 lỗi — Mode A)*
- **Q6. Kết quả T2:** `Tự hoàn thành` *(264 giây · 1 lỗi — đọc câu hỏi làm rõ AI hơi dài trên tablet, kéo thời gian tới lúc Apply lên ~8.50m)*
- **Q7. Kết quả T3:** `Tự hoàn thành` *(138 giây · 0 lỗi — áp dụng lịch tối)*
- **Q8. Kết quả T4:** `Tự hoàn thành` *(191 giây · 0 lỗi — phiên 45p, takeaway phễu TOFU-MOFU-BOFU)*
- **Q9. Kết quả T5:** `Tự hoàn thành` *(198 giây · 1 lỗi — cuộn ngang trên 768px mới thấy nút Thích ứng để tạm dừng 1 ngày chạy chiến dịch)*
- **Q10–Q19. Điểm SUS (1→10):** `4 - 2 - 4 - 2 - 4 - 3 - 4 - 2 - 5 - 2` *(SUS = **75.0**)*
  - Q10: `4` · Q11: `2` · Q12: `4` · Q13: `2` · Q14: `4` · Q15: `3` · Q16: `4` · Q17: `2` · Q18: `5` · Q19: `2`
- **Q20. Ý kiến đóng góp khác:**
  > Hệ thống gợi ý lộ trình Digital Marketing khá logic từ phễu khách hàng đến đo chỉ số CPA/ROAS. Tuy nhiên phần câu hỏi làm rõ trên iPad 768px hơi dài khiến mình mất hơn 8 phút mới chốt xong lịch, và khi mở Thời khóa biểu hay Lộ trình bị tràn chiều ngang, phải kéo qua lại mới bấm được nút Thích ứng.

---

## P08 (`U08`) — Sinh viên khối kinh tế/ngoại ngữ · Ôn thi TOEIC 750+
- **Thông tin đối chiếu (DB / Điều phối viên):** `P08` (`U08`) · `MODE_B` · Apply `4.50m` · Trung bình (`3` ngày hoạt động, `current streak = 3`, `best streak = 3`, `3/3` phiên hợp lệ, `95m` hợp lệ, `0` task quá hạn, draft: `-`) · Ngày thử: `2026-12-14` · Mục tiêu: *Ôn thi TOEIC 750+*
- **Q1. Mã người tham gia ẩn danh:** `P08`
- **Q2. Nhóm người học:** `Sinh viên khối kinh tế/ngoại ngữ`
- **Q3. Thiết bị / Viewport:** `1280px`
- **Q4. Vòng kiểm thử:** `Round 1`
- **Q5. Kết quả T1:** `Tự hoàn thành` *(153 giây · 0 lỗi — 4 khung Mode B)*
- **Q6. Kết quả T2:** `Tự hoàn thành` *(221 giây · 0 lỗi — lộ trình TOEIC Part 5 & Part 7)*
- **Q7. Kết quả T3:** `Tự hoàn thành` *(109 giây · 0 lỗi — áp dụng lịch)*
- **Q8. Kết quả T4:** `Tự hoàn thành` *(174 giây · 1 lỗi — lần đầu bấm kết thúc sớm hơi lúng túng vị trí nhập takeaway, sau hoàn tất đủ)*
- **Q9. Kết quả T5:** `Tự hoàn thành` *(156 giây · 0 lỗi — kiểm tra luồng tái tối ưu lịch)*
- **Q10–Q19. Điểm SUS (1→10):** `4 - 2 - 5 - 1 - 4 - 2 - 4 - 2 - 4 - 2` *(SUS = **80.0**)*
  - Q10: `4` · Q11: `2` · Q12: `5` · Q13: `1` · Q14: `4` · Q15: `2` · Q16: `4` · Q17: `2` · Q18: `4` · Q19: `2`
- **Q20. Ý kiến đóng góp khác:**
  > Trên máy tính mình tạo mục tiêu và áp dụng lịch khá mượt (khoảng 4.5 phút), giữ đều chuỗi 3 ngày liền với ô nháp Scratchpad để ghi chú mẹo từ loại Part 5 ngay trong màn hình bấm giờ học rất tiện, không phải mở thêm app ngoài. Khi bấm dừng phiên sớm nên mở thẳng khung nhập Takeaway kèm hướng dẫn 1 dòng để người mới không bỏ sót.

---

## P09 (`U09`) — Người chuyển ngành · Thiết kế UI/UX cơ bản với Figma
- **Thông tin đối chiếu (DB / Điều phối viên):** `P09` (`U09`) · `MODE_A` · Apply `11.50m` · Ít/mới thử (`2` ngày hoạt động, `current streak = 1`, `best streak = 1`, `2/2` phiên hợp lệ, `53m` hợp lệ, `0` task quá hạn, draft: `-`) · Ngày thử: `2026-12-15` · Mục tiêu: *Thiết kế UI/UX cơ bản với Figma*
- **Q1. Mã người tham gia ẩn danh:** `P09`
- **Q2. Nhóm người học:** `Người chuyển ngành`
- **Q3. Thiết bị / Viewport:** `375px`
- **Q4. Vòng kiểm thử:** `Round 1`
- **Q5. Kết quả T1:** `Tự hoàn thành` *(228 giây · 1 lỗi — tìm lâu mục Thời gian rảnh trên mobile)*
- **Q6. Kết quả T2:** `Tự hoàn thành` *(289 giây · 1 lỗi — hơi khựng trước các nhãn pha trộn tiếng Anh/tiếng Việt trên 375px, tổng thời gian tới Apply ~11.50m)*
- **Q7. Kết quả T3:** `Tự hoàn thành` *(146 giây · 0 lỗi — áp dụng lịch Figma 3 buổi/tuần)*
- **Q8. Kết quả T4:** `Tự hoàn thành` *(234 giây · 1 lỗi — phiên đầu thiếu takeaway, sau tự vào bổ sung hoàn tất)*
- **Q9. Kết quả T5:** `Chưa hoàn thành` *(360 giây · 2 lỗi — mở chi tiết lộ trình trên 375px nhưng menu `...` không có nút Tạm dừng, hết 6 phút)*
- **Q10–Q19. Điểm SUS (1→10):** `4 - 3 - 4 - 2 - 4 - 3 - 5 - 2 - 4 - 2` *(SUS = **72.5**)*
  - Q10: `4` · Q11: `3` · Q12: `4` · Q13: `2` · Q14: `4` · Q15: `3` · Q16: `5` · Q17: `2` · Q18: `4` · Q19: `2`
- **Q20. Ý kiến đóng góp khác:**
  > Lộ trình Figma chia bài thực hành 25–30 phút rất dễ tiếp cận cho người mới bắt đầu. Tuy nhiên trên điện thoại 375px mình mất hơn 11 phút mới tìm đủ chỗ cấu hình và áp dụng lịch do nhãn tiếng Anh xen tiếng Việt hơi rối; trong trang chi tiết một lộ trình cũng nên đặt luôn nút "Tạm dừng lộ trình" thay vì chỉ giấu ở màn hình ngoài.

---

## P10 (`U10`) — Khác · Quản lý dự án Agile/Scrum
- **Thông tin đối chiếu (DB / Điều phối viên):** `P10` (`U10`) · `MODE_A` · Apply `14.75m` · Ít/mới thử (`0` ngày hoạt động, `current streak = 0`, `best streak = 0`, `0/1` phiên hợp lệ [`1` phiên `CANCELLED`], `0m` hợp lệ, `1` task quá hạn, draft: `AI_RECOVERY`) · Ngày thử: `2026-12-15` · Mục tiêu: *Quản lý dự án Agile/Scrum*
- **Q1. Mã người tham gia ẩn danh:** `P10`
- **Q2. Nhóm người học:** `Khác`
- **Q3. Thiết bị / Viewport:** `768px`
- **Q4. Vòng kiểm thử:** `Round 1`
- **Q5. Kết quả T1:** `Tự hoàn thành` *(215 giây · 1 lỗi — nhầm giữa Mode A và Mode B trước khi sửa lại)*
- **Q6. Kết quả T2:** `Tự hoàn thành` *(295 giây · 1 lỗi — mất thời gian phân biệt duyệt cột mốc với xếp lịch, đẩy tổng thời gian tới Apply lên ~14.75m)*
- **Q7. Kết quả T3:** `Tự hoàn thành` *(162 giây · 1 lỗi — kiểm tra kỹ xem Áp dụng có sửa giờ bận không)*
- **Q8. Kết quả T4:** `Chưa hoàn thành` *(360 giây · 2 lỗi — hủy phiên sớm ở phút 11 và chưa ghi takeaway)*
- **Q9. Kết quả T5:** `Chưa hoàn thành` *(360 giây · 2 lỗi — mở khôi phục lịch ở dạng DRAFT nhưng bị tràn ngang trên 768px nên hết giờ trước khi Apply)*
- **Q10–Q19. Điểm SUS (1→10):** `4 - 3 - 4 - 2 - 4 - 3 - 4 - 3 - 4 - 2` *(SUS = **67.5**)*
  - Q10: `4` · Q11: `3` · Q12: `4` · Q13: `2` · Q14: `4` · Q15: `3` · Q16: `4` · Q17: `3` · Q18: `4` · Q19: `2`
- **Q20. Ý kiến đóng góp khác:**
  > Ý tưởng kết hợp tạo lộ trình học Agile với đồng hồ tập trung rất hữu ích cho người đi làm mới thử công cụ. Lần đầu dùng mình mất gần 15 phút mới chốt được lịch vì hơi rối giữa duyệt cột mốc với xếp lịch, rồi màn hình 768px lại bị tràn ngang khi mở lịch khôi phục, nên có hướng dẫn nhanh 3 bước cho người mới.
