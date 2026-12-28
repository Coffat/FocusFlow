# Báo Cáo Tổng Hợp Đánh Giá Khả Dụng (UAT) & Thang Điểm SUS — Vòng 1 (FocusFlow)

## 1. Bối cảnh, Nguồn dữ liệu gốc & Hồ sơ người tham gia

- **Phạm vi thực nghiệm:** Vòng 1 đánh giá khả dụng (`n = 10`, mã ẩn danh `P01`–`P10`), thực hiện theo quy trình tại [protocol.md](../usability/protocol.md) và bộ 5 tác vụ tại [tasks.md](../usability/tasks.md). **Vòng 2 đã đo ngày 24/12/2026, xem [báo cáo](../../../docs_ute/07_minh_chung/tai_lieu_pdf/summary-vong-2.pdf).**
- **Mốc thời gian & phiên bản triển khai:**
  - Phiên quan sát tác vụ `T1`–`T5`: `10–15/12/2026`.
  - Cửa sổ dữ liệu CSDL staging (`KPI-1..KPI-3`): `2026-12-10 00:00+07` → `2026-12-17 23:59:59+07`, bản triển khai staging `sha-db36385051d5`.
  - Phiếu Google Form (thông tin phiên, 10 câu SUS và 3 câu hỏi mở): ghi nhận ngày `19/12/2026`.
- **4 tệp dữ liệu gốc Vòng 1 (nguồn chuẩn duy nhất, không chứa PII):**
  1. `Đánh giá trải nghiệm sử dụng FocusFlow — Vòng 1.csv` — 10 phản hồi Google Form (`P01`–`P10`, `19/12/2026`): nhóm đối tượng, thiết bị, công cụ từng dùng, 10 mục SUS và 3 câu trả lời mở.
  2. [results-metrics.csv](results-metrics.csv) — 50 dòng quan sát tác vụ (`P01`–`P10` × `T1`–`T5`: `success`, `time_sec`, `errors`, `sus_q1..sus_q10`, `notes`), đối khớp 100% điểm SUS với CSV Google Form.
  3. [staging-kpi-rows-check.csv](staging-kpi-rows-check.csv) — 10 dòng chỉ số KPI trích xuất chỉ đọc từ CSDL staging cho 10 tài khoản ẩn danh `U01`–`U10` tương ứng `P01`–`P10`.
  4. [staging-kpis.json](staging-kpis.json) — Tổng hợp `KPI-1`, `KPI-2`, `KPI-3` từ [staging-kpi-rows-check.csv](staging-kpi-rows-check.csv) (`staging_tag: sha-db36385051d5`, `U01–U10 on staging`).

### 1.1 Phân bổ người tham gia (`n = 10`, `P01`–`P10` ↔ `U01`–`U10`)

- **Theo nhóm mục tiêu (Google Form):**
  - **Người đi làm học thêm kỹ năng (P2):** `4` người (`P05, P06, P07, P09`).
  - **Người ôn chứng chỉ / kỳ thi có hạn chót (P3):** `3` người (`P02, P03, P04`).
  - **Sinh viên tự học / ôn thi (P1):** `2` người (`P01, P08`).
  - **Khác:** `1` người (`P10`).
- **Theo thiết bị & viewport:**
  - **Máy tính (`1280px`):** `4` người (`P01, P04, P05, P08`).
  - **Điện thoại (`375px`):** `3` người (`P02, P06, P09`).
  - **Máy tính bảng (`768px`):** `3` người (`P03, P07, P10`).
- **Theo kinh nghiệm công cụ lập kế hoạch trước đó:** Google Calendar (`3`: `P02, P03, P08`), Chưa dùng (`3`: `P04, P09, P10`), Notion (`1`: `P01`), Todoist / ứng dụng việc cần làm (`1`: `P05`), Bảng tính Excel tự kẻ (`1`: `P06`), Trello (`1`: `P07`).
- **Đa dạng lĩnh vực học tập:** 2 mục tiêu CNTT (`P01`: Backend Go & Docker, `P05`: Web Frontend) và 8 mục tiêu ngoài CNTT (`P02`: IELTS 7.0, `P03`: Kế toán trưởng VAS/IFRS, `P04`: JLPT N3, `P06`: Excel nâng cao & Power BI, `P07`: Digital Marketing, `P08`: TOEIC 750+, `P09`: UI/UX Figma, `P10`: Agile/Scrum).

---

## 2. Tổng hợp 5 Chỉ số Nghiệm thu (KPI-1 .. KPI-5)

| Chỉ số | Tên & định nghĩa | Ngưỡng mục tiêu | Kết quả Vòng 1 | Nguồn xác minh | Kết luận |
|---|---|---:|---|---|---|
| **KPI-1** | Thời gian tạo kế hoạch đến khi Apply (trung vị) | `≤ 5.0 phút` | **4.88 phút** (`n = 10`, khoảng `2.25–14.75 phút`, `no_apply_in_window: []`) | [staging-kpis.json](staging-kpis.json) | **Đạt** |
| **KPI-2** | Tỷ lệ hoàn thành nhiệm vụ trong phiên | `≥ 80.0%` | **92.5%** (`49 / 53`) | [staging-kpis.json](staging-kpis.json) | **Đạt** |
| **KPI-3** | Tỷ lệ duy trì kế hoạch (Plan Adherence) | `≥ 70.0%` | **92.6%** (`50 / 54`) | [staging-kpis.json](staging-kpis.json) | **Đạt** |
| **KPI-4** | Tỷ lệ hoàn thành tác vụ độc lập (TSR, `T1`–`T5`) | `≥ 90.0%` | **94.0%** (`47 / 50`; trung vị `173.0s`; `20` lỗi) | [results-metrics.csv](results-metrics.csv) | **Đạt** |
| **KPI-5** | Điểm khả dụng hệ thống SUS (trung bình) | `≥ 80.0 / 100` | **80.25 / 100** (trung vị `81.25`, `SD = 7.12`, `6/10 ≥ 80`) | Google Form CSV & [results-metrics.csv](results-metrics.csv) | **Đạt sát ngưỡng (+0.25)** |

---

> **Ghi chú 24/12/2026:** `KPI-3` trong báo cáo này đo theo định nghĩa cũ (duy trì kế hoạch ≥ 70%). KPI-3 hiện hành là tỷ lệ nhiệm vụ được xếp lịch ≥ 95%, xem [báo cáo đo lại](../../../docs_ute/07_minh_chung/tai_lieu_pdf/summary-vong-1-do-lai.pdf); tính lại cho nhóm P01–P10 ngày 24/12/2026 được **100% (67/67)**, xem [số liệu](staging-kpi-rows-check-kpi3-moi.csv).

## 3. Kiểm chứng Chỉ số CSDL Staging (`KPI-1`, `KPI-2`, `KPI-3`)

Trích xuất qua truy vấn chỉ đọc [staging_kpi_rows.sql](../../../scripts/usability/staging_kpi_rows.sql) trên môi trường staging (`sha-db36385051d5`, cửa sổ `2026-12-10 00:00+07` → `2026-12-17 23:59:59+07`) và tổng hợp bằng [compute_staging_kpis.py](../../../scripts/usability/compute_staging_kpis.py). Toàn bộ `10/10` tài khoản ẩn danh `U01`–`U10` đều được tìm thấy (`accounts_not_found = []`) và có bản ghi Apply trong cửa sổ (`no_apply_in_window = []`).

| Mã người tham gia | Tài khoản staging | Tìm thấy | `KPI-1` (phút) | `KPI-2` (hoàn thành / dự kiến) | `KPI-3` (giữ lịch / đến hạn) |
|---|---|---|---:|---:|---:|
| `P01` | `U01` | `t` | `2.25` | `12 / 12` (100.0%) | `12 / 12` (100.0%) |
| `P02` | `U02` | `t` | `4.25` | `8 / 9` (88.9%) | `9 / 9` (100.0%) |
| `P03` | `U03` | `t` | `3.75` | `7 / 7` (100.0%) | `7 / 7` (100.0%) |
| `P04` | `U04` | `t` | `3.25` | `7 / 7` (100.0%) | `7 / 7` (100.0%) |
| `P05` | `U05` | `t` | `6.50` | `3 / 4` (75.0%) | `3 / 4` (75.0%) |
| `P06` | `U06` | `t` | `5.25` | `5 / 5` (100.0%) | `5 / 6` (83.3%) |
| `P07` | `U07` | `t` | `8.50` | `2 / 3` (66.7%) | `2 / 3` (66.7%) |
| `P08` | `U08` | `t` | `4.50` | `3 / 3` (100.0%) | `3 / 3` (100.0%) |
| `P09` | `U09` | `t` | `11.50` | `2 / 2` (100.0%) | `2 / 2` (100.0%) |
| `P10` | `U10` | `t` | `14.75` | `0 / 1` (0.0%) | `0 / 1` (0.0%) |
| **Tổng hợp (`n = 10`)** | **`U01`–`U10`** | **`10/10`** | **Trung vị `4.88`** | **`49 / 53` (`92.5%`)** | **`50 / 54` (`92.6%`)** |

---

## 4. Kết quả Hoàn thành Tác vụ (`KPI-4`: TSR, Thời gian & Lỗi)

Tính trực tiếp từ [results-metrics.csv](results-metrics.csv) bằng lệnh `python3 scripts/usability/compute_metrics.py docs/testing/uat-sus-report/results-metrics.csv`:
- **TSR tổng thể:** **`94.0%`** (`47/50` lượt thành công độc lập), đạt ngưỡng `≥ 90%`.
- **Trung vị thời gian thực hiện:** **`173.0 giây`** (~2 phút 53 giây/tác vụ).
- **Tổng số lỗi cản trở:** **`20` lỗi** (`0.40` lỗi/lượt). Không có tác vụ hay phiếu SUS bị thiếu (`missing_tasks = {}`, `missing_sus = []`).

### 4.1 Phân tích theo từng tác vụ (`T1`–`T5`)

| Mã | Mô tả tác vụ ([tasks.md](../usability/tasks.md)) | Số lượt | Thành công | TSR (%) | Trung vị thời gian (s) | Số lỗi | Ghi nhận chính |
|---|---|---:|---:|---:|---:|---:|---|
| **T1** | Tạo tài khoản & lưu thời gian rảnh tuần | 10 | 10 | **100.0%** | 179.0 | 4 | Ổn định trên desktop; `P02`, `P09` mất nhịp tìm *Thời gian rảnh* trên mobile `375px`; `P06`, `P10` nhầm giữa Mode A/B trước khi lưu đúng. |
| **T2** | Tạo mục tiêu & duyệt Milestones lộ trình | 10 | 10 | **100.0%** | 243.0 | 3 | Mất nhiều thời gian nhất do đọc câu hỏi làm rõ và duyệt danh sách cột mốc; `P09`, `P10` chững lại ở thuật ngữ pha trộn Anh–Việt và phân biệt bước duyệt cột mốc với xếp lịch. |
| **T3** | Nhận biết `DRAFT` & chủ động Áp dụng lịch | 10 | 10 | **100.0%** | 121.0 | 2 | Nhanh nhất trong 5 tác vụ; `P05`, `P10` kiểm tra kỹ trước khi bấm Áp dụng vì nhãn *Bản nháp* Bước 4 chưa nổi bật. |
| **T4** | Bắt đầu phiên học, kết thúc & ghi Takeaway | 10 | 9 | **90.0%** | 175.0 | 4 | `1` ca không đạt (`P10` hủy phiên ở phút 11 và bỏ qua bước nhập Takeaway); `P08`, `P09` lúng túng vị trí nhập Takeaway khi dừng sớm. |
| **T5** | Tạm dừng / Khôi phục kế hoạch khi bận đột xuất | 10 | 8 | **80.0%** | 167.5 | 7 | Điểm nghẽn lớn nhất (`2` ca thất bại): `P09` không thấy nút Tạm dừng trong trang chi tiết `/roadmaps/:id` (`375px`); `P10` gặp tràn ngang `768px` trên bản nháp `AI_RECOVERY` nên hết giờ trước khi Apply. |
| **Tổng** | **T1–T5** | **50** | **47** | **94.0%** | **173.0** | **20** | **Đạt ngưỡng `≥ 90%`; ưu tiên khắc phục T5 và giao diện `768px`/`375px`.** |

### 4.2 Phân tích theo kích thước màn hình (Viewport)

| Thiết bị / Viewport | Số người | Số lượt | Thành công | TSR (%) | Trung vị thời gian (s) | Số lỗi | Ghi chú trải nghiệm |
|---|---:|---:|---:|---:|---:|---:|---|
| **Máy tính (`1280px`)** | 4 (`P01, P04, P05, P08`) | 20 | 20 | **100.0%** | 154.5 | 2 | Mượt nhất; `4/4` người hoàn thành `5/5` tác vụ. |
| **Điện thoại (`375px`)** | 3 (`P02, P06, P09`) | 15 | 14 | **93.3%** | 194.0 | 8 | Khó tìm *Thời gian rảnh* ở menu trượt (T1) và thiếu nút *Tạm dừng* ở trang chi tiết lộ trình (T5). |
| **Máy tính bảng (`768px`)** | 3 (`P03, P07, P10`) | 15 | 13 | **86.7%** | 191.0 | 10 | Nhiều lỗi nhất do tràn ngang tại `/schedule` và `/roadmaps` (`DEF-QA-008`). |

---

## 5. Kết quả Thang điểm SUS (`KPI-5`) & Phân tích Phản hồi Mở

- **Điểm SUS trung bình:** **`80.25 / 100`** — **Đạt sát ngưỡng mục tiêu `≥ 80` (`+0.25`)**.
- **Trung vị:** **`81.25`** · **Độ lệch chuẩn (`SD`):** **`7.12`** · **Khoảng dao động:** **`67.5` (`P10`) – `90.0` (`P01`)** · **Số người đạt `≥ 80`:** **`6 / 10`**.

### 5.1 Bảng điểm SUS chi tiết từng người tham gia (`P01`–`P10`)

| Mã | Nhóm đối tượng (Google Form) | Thiết bị | Q1 | Q2 | Q3 | Q4 | Q5 | Q6 | Q7 | Q8 | Q9 | Q10 | Điểm SUS |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `P01` | Sinh viên tự học / ôn thi (P1) | Máy tính (`1280px`) | 5 | 2 | 5 | 1 | 5 | 2 | 5 | 1 | 4 | 2 | **90.0** |
| `P02` | Người ôn chứng chỉ / kỳ thi có hạn chót (P3) | Điện thoại (`375px`) | 5 | 2 | 4 | 1 | 5 | 2 | 5 | 2 | 4 | 2 | **85.0** |
| `P03` | Người ôn chứng chỉ / kỳ thi có hạn chót (P3) | Máy tính bảng (`768px`) | 5 | 2 | 4 | 1 | 5 | 2 | 5 | 2 | 4 | 2 | **85.0** |
| `P04` | Người ôn chứng chỉ / kỳ thi có hạn chót (P3) | Máy tính (`1280px`) | 5 | 1 | 5 | 2 | 5 | 2 | 4 | 1 | 4 | 2 | **87.5** |
| `P05` | Người đi làm học thêm kỹ năng (P2) | Máy tính (`1280px`) | 4 | 2 | 4 | 2 | 4 | 2 | 5 | 2 | 4 | 2 | **77.5** |
| `P06` | Người đi làm học thêm kỹ năng (P2) | Điện thoại (`375px`) | 5 | 2 | 4 | 2 | 5 | 2 | 5 | 2 | 4 | 2 | **82.5** |
| `P07` | Người đi làm học thêm kỹ năng (P2) | Máy tính bảng (`768px`) | 4 | 2 | 4 | 2 | 4 | 3 | 4 | 2 | 5 | 2 | **75.0** |
| `P08` | Sinh viên tự học / ôn thi (P1) | Máy tính (`1280px`) | 4 | 2 | 5 | 1 | 4 | 2 | 4 | 2 | 4 | 2 | **80.0** |
| `P09` | Người đi làm học thêm kỹ năng (P2) | Điện thoại (`375px`) | 4 | 3 | 4 | 2 | 4 | 3 | 5 | 2 | 4 | 2 | **72.5** |
| `P10` | Khác | Máy tính bảng (`768px`) | 4 | 3 | 4 | 2 | 4 | 3 | 4 | 3 | 4 | 2 | **67.5** |

### 5.2 Phân rã SUS theo thiết bị, nhóm đối tượng và từng câu hỏi

- **Theo thiết bị:**
  - Máy tính (`1280px`, `n = 4`): **`83.75`**
  - Điện thoại (`375px`, `n = 3`): **`80.00`**
  - Máy tính bảng (`768px`, `n = 3`): **`75.83`** *(thấp nhất, phản ánh trực tiếp lỗi tràn ngang `768px`)*
- **Theo nhóm đối tượng:**
  - Người ôn chứng chỉ / kỳ thi có hạn chót (P3, `n = 3`): **`85.83`**
  - Sinh viên tự học / ôn thi (P1, `n = 2`): **`85.00`**
  - Người đi làm học thêm kỹ năng (P2, `n = 4`): **`76.88`**
  - Khác (`n = 1`): **`67.50`**
- **Điểm nổi bật theo 10 mục SUS (thang đóng góp chuẩn hóa `0..4`):**
  - **Mạnh nhất:** Q7 *“học cách sử dụng rất nhanh”* (`4.60/5`, đóng góp `3.60/4`), Q1 *“muốn dùng thường xuyên”* (`4.50/5`, `3.50/4`), Q5 *“chức năng phối hợp tốt”* (`4.50/5`, `3.50/4`), Q4 *“không cần hỗ trợ kỹ thuật”* (`1.60/5`, `3.40/4`).
  - **Cần cải thiện nhất:** Q6 *“nhiều điểm thiếu nhất quán”* (`2.30/5`, đóng góp `2.70/4` — thấp nhất), Q2 *“phức tạp hơn mức cần thiết”* (`2.10/5`, `2.90/4`), Q10 *“cần học nhiều thứ trước khi bắt đầu”* (`2.00/5`, `3.00/4`).

### 5.3 Mã hóa tổng hợp 3 câu hỏi mở (Google Form `19/12/2026`)

| Chủ đề câu hỏi mở | Nhóm ý kiến chính | Tần suất / Người nêu |
|---|---|---|
| **Hữu ích nhất** | Chia phiên 25–50 phút vừa sức, vào bàn học ngay qua *Hôm nay học gì* | `4` (`P04, P05, P06, P09`) |
| | *Tạm dừng* + Domino Shift giữ nguyên giờ rảnh & đồng bộ WebCal | `2` (`P01, P03`) |
| | Ghi chú *Scratchpad* & *Takeaway* ngay trong phiên học | `2` (`P02, P08`) |
| | Gợi ý lộ trình logic gắn đồng hồ tập trung | `2` (`P07, P10`) |
| **Bối rối / mất thời gian nhất** | Tràn ngang trên máy tính bảng `768px` (lịch tuần, nút Thích ứng, khôi phục quá hạn) | `3` (`P03, P07, P10`) |
| | Khó tìm *Thời gian rảnh* trên mobile `375px` & thiếu nút *Tạm dừng* ở trang chi tiết lộ trình | `2` (`P02, P09`) |
| | Nhãn *Bản nháp* ở Bước 4 chưa đủ nổi bật so với lịch chính thức | `2` (`P01, P05`) |
| | Thuật ngữ pha trộn Anh–Việt / dịch sát nghĩa & nhầm Mode A/B khi mới dùng | `3` (`P06, P09, P10`) |
| | Liên kết tài liệu tham khảo IT lẫn vào lộ trình phi-IT | `1` (`P04`) |
| | Chưa rõ vị trí nhập *Takeaway* khi dừng phiên sớm | `1` (`P08`) |
| **Đề xuất sửa ưu tiên** | Sửa tràn ngang `768px` ở `/schedule` và `/roadmaps` | `3` (`P03, P07, P10`) |
| | Đưa *Thời gian rảnh* ra menu mobile & bổ sung nút *Tạm dừng* trong trang chi tiết lộ trình | `2` (`P02, P09`) |
| | Gắn nhãn *Bản nháp* rõ ràng cạnh tiêu đề Bước 4 | `2` (`P01, P05`) |
| | Việt hóa tự nhiên, thống nhất thuật ngữ & bổ sung hướng dẫn nhanh 3 bước / mở thẳng khung *Takeaway* | `4` (`P06, P08, P09, P10`) |
| | Lọc chặt tài liệu tham khảo theo đúng chuyên ngành phi-IT | `1` (`P04`) |

---

## 6. Kết luận & Kế hoạch Chuẩn bị Vòng 2

- Ở Vòng 1 (`n = 10`), FocusFlow đạt toàn bộ `5/5` chỉ số nghiệm thu mục tiêu (**KPI-1 `4.88 phút`**, **KPI-2 `92.5%`**, **KPI-3 `92.6%`**, **KPI-4 TSR `94.0%`**, **KPI-5 SUS `80.25`**), tuy nhiên **SUS mới vượt ngưỡng `+0.25` điểm** và tập trung ma sát ở tablet `768px`, điều hướng mobile `375px`, luồng T5 và chất lượng tài liệu phi-IT.
- Ngày 23/12/2026, nhóm kiểm tra lại 13 phát hiện trên bản local. Có 12 phát hiện đã xử lý trong phạm vi kiểm tra và một phát hiện khi đó còn mở. Các thay đổi gồm điều hướng giờ rảnh, thao tác tạm dừng và tiếp tục, hướng dẫn người mới, kiểm tra đầu vào và xử lý AI. [Kết quả sau sửa](findings.md) tách riêng bằng chứng tự động, [thử nghiệm với mô hình thật](retest-ai.csv) và số liệu người tham gia ban đầu.
- **Độ trễ lập kế hoạch (M-07, DEF-T05) còn mở chờ đo trên staging.** [EXP-19 đo lại ngày 25/12](../../../docs_ute/07_minh_chung/tai_lieu_pdf/exp_19_five_layer_eval_rerun_2026-12-25.pdf) có p95 54,8 giây với tối đa 6 cột mốc (đạt mục tiêu EVAL-07 hiện hành ≤ 60 giây; lần đo ngày 24/12 đạt 28,9 giây), nhưng còn 1 lượt vượt trần 60 giây của NFR-PERF-001 lúc gateway chậm (D10 lượt 1: 61,5 giây). Tính cả lộ trình dài, p95 là 59,9 giây. Hai ca phiên ngắn tạo lịch một phần, cần kiểm tra người học có nhận biết phần chưa xếp và bước xác nhận hay không.
- Vòng 2 cần nhóm mới không trùng P01–P10, cùng năm tác vụ và cách đo trong [quy trình](../usability/protocol.md). Đối chiếu riêng T1 trên điện thoại, T5 trên điện thoại và tablet, thời gian nhận biết bản nháp và phản hồi về phiên ngắn. Giữ nguyên dữ liệu vòng 1.
