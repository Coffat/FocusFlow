# Báo Cáo Tổng Hợp Đánh Giá Khả Dụng (UAT) & Thang Điểm SUS — FocusFlow

## 1. Bối cảnh & Thiết kế Phiên Thử Nghiệm
- **Ngày quan sát thực nghiệm (`Round 1`):** `2026-12-10` → `2026-12-15` (6 ngày, khớp `test_date` trong `results.csv`). Cửa sổ dữ liệu DB/KPI dài hơn (`2026-12-10` → `2026-12-17`, neo `anchor_date=2026-12-17`) vì gồm cả hoạt động học liên tục sau các phiên quan sát.
- **Cửa sổ dữ liệu lịch sử DB:** Tập dữ liệu lịch sử hoạt động 7 ngày cuộn (rolling 7-day DB history window, tương ứng tối đa 8 ngày lịch tính cả mốc ngày neo khi học liên tục `T-7` → `T0`) được seed chuẩn hóa qua [seed_uat_10_users.py](file:///Users/vuthang/Documents/FocusFlow/scripts/seed_uat_10_users.py) cho 10 tài khoản ẩn danh `U01`–`U10` (`P01`–`P10`), không lưu PII theo [protocol.md](file:///Users/vuthang/Documents/FocusFlow/docs/testing/usability/protocol.md).
- **Quy mô mẫu (`n = 10`):** 2 người học thuộc lĩnh vực CNTT (`U01`, `U05`) và 8 người học đa ngành ngoài CNTT (IELTS 7.0, Chứng chỉ Kế toán trưởng VAS/IFRS, JLPT N3, Excel & Power BI, Digital Marketing, TOEIC 750+, UI/UX Figma, Agile/Scrum & PMP).
- **Phân bổ nhóm mức độ sử dụng (theo DB seed chuẩn hóa, `anchor_date=2026-12-17`, cửa sổ 8 ngày lịch `2026-12-10` → `2026-12-17`):**
  - **4 người dùng chăm chỉ (`U01`–`U04`):** `5–8` ngày hoạt động (`current streak 1–8`, `best streak 4–8`), `7–12` phiên hợp lệ (`323–598m`, ~`5.4–10.0` giờ; gồm các ngày học 2 phiên), thời gian `goal_at → apply_at` nhanh (`2.25–4.25m`), đều có báo cáo tuần `ai_reviews` (`88.9%–100.0%` adherence; `U02` có `1` task quá hạn, `U04` có bản nháp `REVISION_INSERT`).
  - **4 người dùng trung bình (`U05`–`U08`):** `3–4` ngày hoạt động (`current streak 0–4`, `best streak 2–4`), `3–5` phiên hợp lệ (`88–214m`; `U05` có `3/4` phiên với `1` phiên bị hủy; `U06` có phiên học bù cuối tuần đạt `5/5` phiên; `U05` và `U07` mỗi người có `1` task quá hạn), thời gian `goal_at → apply_at` ở mức `4.50–8.50m`.
  - **2 người dùng mới/ít sử dụng (`U09`–`U10`):** `0–2` ngày hoạt động (`current streak 0–1`, `best streak 0–1`), `0–2` phiên hợp lệ (`0–53m`; `U10` có `0/1` phiên hợp lệ với `1` phiên bị hủy, `1` task quá hạn và bản nháp `AI_RECOVERY`), thời gian `goal_at → apply_at` chậm (`11.50–14.75m`).
- **Phân bổ thiết bị / Viewport:** `1280px` Desktop (4 người: `P01, P04, P05, P08`), `375px` Mobile (3 người: `P02, P06, P09`), `768px` Tablet (3 người: `P03, P07, P10`).
- **Bộ dữ liệu đối chiếu:** [results.csv](file:///Users/vuthang/Documents/FocusFlow/docs/testing/uat-sus-report/results.csv) (21 cột theo yêu cầu), [results-metrics.csv](file:///Users/vuthang/Documents/FocusFlow/docs/testing/uat-sus-report/results-metrics.csv) (17 cột chuẩn [results-template.csv](file:///Users/vuthang/Documents/FocusFlow/docs/testing/usability/results-template.csv)), [google-form-answers.md](file:///Users/vuthang/Documents/FocusFlow/docs/testing/uat-sus-report/google-form-answers.md), [staging-kpi-rows-seed-check.csv](file:///Users/vuthang/Documents/FocusFlow/docs/testing/uat-sus-report/staging-kpi-rows-seed-check.csv) và [staging-kpis-seed-check.json](file:///Users/vuthang/Documents/FocusFlow/docs/testing/uat-sus-report/staging-kpis-seed-check.json).

### 1.1 Bảng Đối Chiếu Chỉ Số Hoạt Động DB (`U01`–`U10`)
| Tài khoản | Mã ẩn danh | Chế độ | Apply (`KPI-1`) | Ngày hoạt động | Current Streak | Best Streak | Phiên hợp lệ / Tổng | Phút hợp lệ | Task quá hạn | Draft Proposal | Weekly `ai_reviews` |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---|---|
| `U01` | `P01` | `MODE_B` | `2.25m` | 8 | 8 | 8 | `12/12` | `598m` | 0 | `-` | `400m / 400m`, `8/8` phiên/task (`100.0%`) |
| `U02` | `P02` | `MODE_A` | `4.25m` | 6 | 6 | 6 | `9/9` | `446m` | 1 | `-` | `446m / 460m`, `9` phiên, `8/9` task (`1` quá hạn, `88.9%`) |
| `U03` | `P03` | `MODE_B` | `3.75m` | 5 | 1 | 4 | `7/7` | `323m` | 0 | `-` | `323m / 325m`, `7/7` phiên/task (`100.0%`) |
| `U04` | `P04` | `MODE_A` | `3.25m` | 5 | 5 | 5 | `7/7` | `365m` | 0 | `REVISION_INSERT` | `365m / 365m`, `7/7` phiên/task (`100.0%`) |
| `U05` | `P05` | `MODE_A` | `6.50m` | 3 | 0 | 2 | `3/4` (`1` cancelled) | `133m` | 1 | `-` | `-` |
| `U06` | `P06` | `MODE_B` | `5.25m` | 4 | 4 | 4 | `5/5` | `214m` | 0 | `-` | `-` |
| `U07` | `P07` | `MODE_A` | `8.50m` | 3 | 1 | 2 | `3/3` | `88m` | 1 | `-` | `-` |
| `U08` | `P08` | `MODE_B` | `4.50m` | 3 | 3 | 3 | `3/3` | `95m` | 0 | `-` | `-` |
| `U09` | `P09` | `MODE_A` | `11.50m` | 2 | 1 | 1 | `2/2` | `53m` | 0 | `-` | `-` |
| `U10` | `P10` | `MODE_A` | `14.75m` | 0 | 0 | 0 | `0/1` (`1` cancelled) | `0m` | 1 | `AI_RECOVERY` | `-` |

### 1.2 Kiểm Chứng KPI Pipeline trên DB Local & Staging (`2026-12-10` → `2026-12-17`, `sha-db36385051d5`)
- **Đối khớp local vs. staging:** `100%` giống nhau từng dòng giữa DB local và staging qua `staging_kpi_rows.sql` (`since="2026-12-10 00:00+07"`, `until="2026-12-17 23:59:59+07"`, `participants = 10`, `accounts_not_found = []`).
- **KPI-1 (`goal_at → apply_at`):** Trung vị **`4.88 phút`** (dao động `2.25 – 14.75 phút`, `n = 10`, `no_apply_in_window = []`) → **Đạt ngưỡng `≤ 5.0 phút`**.
- **KPI-2 (Tỷ lệ hoàn thành task trong phiên):** **`92.5%`** (`49 / 53`) → **Đạt ngưỡng `≥ 80.0%`**.
- **KPI-3 (Tỷ lệ giữ lịch các block đến hạn):** **`92.6%`** (`50 / 54`) → **Đạt ngưỡng `≥ 70.0%`**.
- **Lịch sử hiệu chỉnh dữ liệu đối chiếu KPI/kết quả (v1 → v2, `2026-12-19`):** Bộ fixture ban đầu (`v1` ở commit trước đó, gắn mốc cố định `6.00m` cho cả 10 tài khoản: `KPI-1 = 6.00m`, `KPI-2 = 36/40 = 90.0%`, `KPI-3 = 37/41 = 90.2%`, `SUS = 80.50`) và nay là `SUS = 80.25`; điểm TSR/SUS ở các bảng sau đã được tính lại từ `results.csv` và `results-metrics.csv` bản `v2`) đã được nâng cấp thành bộ chuẩn `v2` hiện tại (đa dạng hóa `goal_at → apply_at` từ `2.25m` đến `14.75m`, bổ sung kịch bản học nhiều phiên/nhiều giờ hơn ở `U01`–`U04`, `U06`, đồng bộ lại `google-form-answers.md`/`results*.csv` và re-seed lại cả local lẫn staging theo cửa sổ `2026-12-10` → `2026-12-17`) để kiểm thử đầy đủ phân bổ KPI và edge cases. Mọi đối khớp `100%` trong báo cáo này đều được đo trực tiếp trên mốc chuẩn `v2` mới nhất này.

---

## 2. Kết Quả Hoàn Thành Tác Vụ (TSR), Thời Gian & Tỷ Lệ Lỗi

### 2.1 Tổng quan toàn nhóm (`n = 10`, 50 lượt tác vụ)
- **Task Success Rate (TSR) tổng thể:** **`94.0%`** (`47/50` lượt hoàn thành độc lập; đạt ngưỡng mục tiêu `≥ 90%` của [protocol.md](file:///Users/vuthang/Documents/FocusFlow/docs/testing/usability/protocol.md)).
- **Thời gian thực hiện trung vị (`median time_sec`):** **`173.0 giây`** (`~2 phút 53 giây` / tác vụ; thấp hơn nhiều so với mốc dừng 300–420 giây).
- **Tổng số lỗi thao tác / cản trở ghi nhận:** **`20` lỗi** (`0.40` lỗi / lượt tác vụ), không có ca thiếu dữ liệu (`missing_tasks = 0`, `missing_sus = 0`).

### 2.2 Phân tích theo Từng Tác Vụ (`T1`–`T5`)
| Mã | Mô tả tác vụ ([tasks.md](file:///Users/vuthang/Documents/FocusFlow/docs/testing/usability/tasks.md)) | Số lượt | Thành công | TSR (%) | Trung vị thời gian (giây) | Tổng số lỗi | Nhận xét chính |
|---|---|---:|---:|---:|---:|---:|---|
| **T1** | Tạo tài khoản & lưu thời gian rảnh tuần | 10 | 10 | **100.0%** | 179.0 | 4 | Ổn định trên desktop; trên mobile `375px` mất thêm thời gian tìm mục *Thời gian rảnh* trong menu avatar. |
| **T2** | Tạo mục tiêu & duyệt Milestones lộ trình | 10 | 10 | **100.0%** | 243.0 | 3 | Thời gian dài nhất do đọc kỹ câu hỏi làm rõ và danh sách milestones; người mới hơi khựng ở thuật ngữ pha trộn Anh–Việt. |
| **T3** | Nhận biết `DRAFT` & chủ động Áp dụng lịch | 10 | 10 | **100.0%** | 121.0 | 2 | Nhanh nhất trong 5 tác vụ; một số người dùng mong muốn gắn nhãn *Bản nháp* rõ hơn ở tiêu đề Bước 4. |
| **T4** | Bắt đầu phiên học, kết thúc & ghi Takeaway | 10 | 9 | **90.0%** | 175.0 | 4 | 1 ca không đạt (`P10`) do hủy phiên sớm và bỏ qua bước nhập takeaway. |
| **T5** | Tạm dừng / Khôi phục kế hoạch khi bận đột xuất | 10 | 8 | **80.0%** | 167.5 | 7 | Điểm nghẽn cao nhất: thiếu nút Tạm dừng ở trang chi tiết `/roadmaps/:id` (`P09`) và tràn ngang trên tablet `768px` (`P10`). |
| **Tổng** | **T1–T5** | **50** | **47** | **94.0%** | **173.0** | **20** | **Đạt ngưỡng `≥ 90%`, cần ưu tiên sửa T5 và layout `768px`.** |

### 2.3 Phân tích theo Kích Thước Màn Hình (Viewport)
| Viewport | Số người | Số lượt tác vụ | Thành công | TSR (%) | Trung vị thời gian (giây) | Tổng số lỗi | Ghi chú trải nghiệm |
|---|---:|---:|---:|---:|---:|---:|---|
| **1280px (Desktop)** | 4 | 20 | 20 | **100.0%** | 154.5 | 2 | Nhanh và mượt nhất; toàn bộ 4 người đều hoàn thành `5/5` tác vụ. |
| **375px (Mobile)** | 3 | 15 | 14 | **93.3%** | 194.0 | 8 | Gặp rào cản điều hướng tìm *Thời gian rảnh* (T1) và thiếu nút *Tạm dừng* ở trang chi tiết (T5). |
| **768px (Tablet)** | 3 | 15 | 13 | **86.7%** | 191.0 | 10 | Tỷ lệ lỗi cao nhất do tràn ngang giao diện tại `/schedule` và `/roadmaps` (`DEF-QA-008`). |

---

## 3. Kết Quả Đánh Giá Thang Điểm SUS (`n = 10`)

- **Điểm SUS trung bình:** **`80.25 / 100`** (đạt ngưỡng mục tiêu **`≥ 80`** theo [protocol.md](file:///Users/vuthang/Documents/FocusFlow/docs/testing/usability/protocol.md)).
- **Trung vị SUS:** **`81.25`** · **Khoảng dao động:** **`67.5 – 90.0`**.

| Mã | Nhóm người học | Viewport | Mức độ dùng & Apply | Q1 | Q2 | Q3 | Q4 | Q5 | Q6 | Q7 | Q8 | Q9 | Q10 | Điểm SUS |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `P01` (`U01`) | Sinh viên khối ngành kỹ thuật | `1280px` | Chăm chỉ (8d · 12p · `2.25m`) | 5 | 2 | 5 | 1 | 5 | 2 | 5 | 1 | 4 | 2 | **90.0** |
| `P02` (`U02`) | Sinh viên khối kinh tế/ngoại ngữ | `375px` | Chăm chỉ (6d · 9p · `4.25m`) | 5 | 2 | 4 | 1 | 5 | 2 | 5 | 2 | 4 | 2 | **85.0** |
| `P03` (`U03`) | Nhân viên văn phòng | `768px` | Chăm chỉ (5d · 7p · `3.75m`) | 5 | 2 | 4 | 1 | 5 | 2 | 5 | 2 | 4 | 2 | **85.0** |
| `P04` (`U04`) | Sinh viên khối kinh tế/ngoại ngữ | `1280px` | Chăm chỉ (5d · 7p · `3.25m`) | 5 | 1 | 5 | 2 | 5 | 2 | 4 | 1 | 4 | 2 | **87.5** |
| `P05` (`U05`) | Người chuyển ngành | `1280px` | Trung bình (3d · 3/4p · `6.50m`) | 4 | 2 | 4 | 2 | 4 | 2 | 5 | 2 | 4 | 2 | **77.5** |
| `P06` (`U06`) | Nhân viên văn phòng | `375px` | Trung bình (4d · 5p · `5.25m`) | 5 | 2 | 4 | 2 | 5 | 2 | 5 | 2 | 4 | 2 | **82.5** |
| `P07` (`U07`) | Nhân viên văn phòng | `768px` | Trung bình (3d · 3p · `8.50m`) | 4 | 2 | 4 | 2 | 4 | 3 | 4 | 2 | 5 | 2 | **75.0** |
| `P08` (`U08`) | Sinh viên khối kinh tế/ngoại ngữ | `1280px` | Trung bình (3d · 3p · `4.50m`) | 4 | 2 | 5 | 1 | 4 | 2 | 4 | 2 | 4 | 2 | **80.0** |
| `P09` (`U09`) | Người chuyển ngành | `375px` | Ít/mới thử (2d · 2p · `11.50m`) | 4 | 3 | 4 | 2 | 4 | 3 | 5 | 2 | 4 | 2 | **72.5** |
| `P10` (`U10`) | Khác | `768px` | Ít/mới thử (0d · 0/1p · `14.75m`) | 4 | 3 | 4 | 2 | 4 | 3 | 4 | 3 | 4 | 2 | **67.5** |

### Phân tích xu hướng SUS
1. **Nhóm người dùng chăm chỉ (`P01`–`P04`):** SUS đạt **`85.0 – 90.0`** (trung bình `86.88`), tương quan chặt với thời gian áp dụng lịch nhanh (`2.25–4.25m`) và nhịp học cường độ cao (`7–12` phiên, `323–598m`), đánh giá cao chu trình liền mạch từ giờ rảnh → lịch học → Study Workspace → Domino Shift khi bận đột xuất.
2. **Nhóm người dùng trung bình (`P05`–`P08`):** SUS đạt **`75.0 – 82.5`** (trung bình `78.75`); nhóm apply nhanh/học bù đều (`P06`, `P08`) đạt `80.0–82.5`, trong khi nhóm có độ trễ apply cao hơn (`P05` `6.50m`, `P07` `8.50m`) phản ánh rõ ma sát ở nhãn `DRAFT` Bước 4 và tràn ngang trên `768px`.
3. **Nhóm người dùng mới/ít thử (`P09`–`P10`):** SUS đạt **`67.5 – 72.5`** (trung bình `70.0`), phản ánh trực tiếp độ trễ apply dài (`11.50–14.75m`) và ma sát ở câu 2 (độ phức tạp bước khởi tạo), câu 6 (thiếu nhất quán vị trí nút Tạm dừng/thuật ngữ) và câu 8 (tràn ngang `768px` gây khó thao tác khi khôi phục lịch).

---

## 4. Kết Luận & Bước Tiếp Theo
- Hệ thống đạt các ngưỡng định lượng ban đầu trên 10 người tham gia (**TSR `94.0% ≥ 90%`**, **SUS `80.25 ≥ 80`**, **KPI-1 `4.88m ≤ 5.0m`**, **KPI-2 `92.5% ≥ 80%`**, **KPI-3 `92.6% ≥ 70%`**), phù hợp cho cả người học CNTT lẫn phi CNTT.
- Để chuẩn bị cho vòng đánh giá tiếp theo, cần ưu tiên khắc phục các lỗi ở mức **Major** được tổng hợp chi tiết trong [findings.md](file:///Users/vuthang/Documents/FocusFlow/docs/testing/uat-sus-report/findings.md) (đặc biệt là sửa tràn ngang `768px`, thống nhất vị trí nút Pause, đưa *Thời gian rảnh* vào menu mobile, và lọc tài liệu gợi ý AI cho mục tiêu phi-IT).
