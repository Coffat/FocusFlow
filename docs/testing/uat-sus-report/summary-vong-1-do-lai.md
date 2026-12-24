# Tổng hợp thực nghiệm người dùng — Vòng 1 (đo lại)

Ngày thu phiếu: 23/12/2026, 21:42–22:35. Người tham gia: 10 (`P21`–`P30`), tất cả dùng máy tính. Phiên bản app: `sha-bf32094db528`, triển khai lúc 21:17 cùng ngày, trước khi người đầu tiên tạo tài khoản (21:24).

**Người quan sát:** Vũ Toàn Thắng theo dõi P21–P25, Phan Đình Duẩn theo dõi P26–P30.

## Kết quả chính

| Chỉ số | Mục tiêu | Kết quả | So với mục tiêu |
|---|---:|---:|---|
| KPI-1: thời gian từ tạo mục tiêu đến áp dụng lịch (trung vị) | ≤ 5 phút | **2,57 phút** (2,29–4,40; 10/10 người) | Đạt |
| KPI-2: nhiệm vụ hoàn thành trong phiên | ≥ 80% | **90,9%** (10/11) | Đạt ngưỡng, nhưng chỉ là phiên học thử |
| KPI-3: tỷ lệ nhiệm vụ được xếp lịch | ≥ 95% | **98,2%** (2.485/2.530) | Đạt |
| KPI-4: tỷ lệ tự hoàn thành tác vụ (TSR) | ≥ 90% | **96%** (48/50) | Đạt |
| KPI-5: SUS trung bình | ≥ 80 | **88,0** (trung vị 90,0; SD 8,56; 8/10 người ≥ 80) | Đạt |

## Số liệu từ máy chủ

Truy vấn chỉ đọc, cửa sổ 00:00–24:00 ngày 23/12/2026. Đủ 10 tài khoản, khớp theo mã người tham gia nhập ở ô Họ và tên.

| Mã | KPI-1 (phút) | KPI-2 | Nhiệm vụ trong lộ trình | Chưa xếp được lịch | T4 ghi tay (giây) | Phiên học trên máy chủ (giây) | Lộ trình cuối buổi |
|---|---:|---:|---:|---:|---:|---:|---|
| P21 | 3,57 | 1/1 | 378 | 0 | 222 | 220 | Đang học |
| P22 | 3,75 | 1/1 | 259 | 8 | 188 | 184 | Đang học |
| P23 | 2,38 | 1/1 | 274 | 0 | 250 | 254 | Đang học |
| P24 | 2,67 | 1/1 | 261 | 0 | 271 | 275 | Đang học |
| P25 | 2,43 | 1/1 | 252 | 0 | 195 | 199 | Đang học |
| P26 | 2,47 | 1/1 | 91 | 0 | 252 | 248 | Tạm dừng |
| P27 | 2,29 | 1/1 | 258 | 0 | 210 | 207 | Tạm dừng |
| P28 | 2,87 | 1/1 | 264 | 0 | 315 | 310 | Tạm dừng |
| P29 | 4,40 | 1/2 | 245 | 36 | 662 | 669 | Tạm dừng |
| P30 | 2,42 | 1/1 | 248 | 0 | 382 | 386 | Tạm dừng |

- **KPI-2:** mỗi người đánh dấu xong một nhiệm vụ sau 3–11 phút của phiên dự kiến 15–35 phút. Phiên thứ hai của P29 bị hủy sau 3 giây, sau khi đã nộp phiếu, và vẫn được tính theo định nghĩa. Con số này cho thấy luồng hoạt động, chưa cho thấy người học hoàn thành bài thật.
- **KPI-3:** định nghĩa đã đổi ngày 24/12/2026, từ “tỷ lệ duy trì kế hoạch ≥ 70%” sang “số nhiệm vụ của lộ trình đã Apply có ít nhất một khối trong lịch chính thức / tổng nhiệm vụ ≥ 95%”. Lý do: chỉ số cũ cần theo dõi nhiều ngày, trong khi mỗi người chỉ tham gia một buổi. **Ngưỡng mới được đặt sau khi đã có số liệu của lần đo này.** Phần chưa xếp được gồm 45 nhiệm vụ, chủ yếu của P22 và P29. Mức duy trì kế hoạch chưa được đo và được ghi là hạn chế.
- **AI:** 375 lượt gọi, 1 lượt hết thời gian chờ (P21, sau 36 giây). Từ lúc tạo mục tiêu đến khi có bản nháp lịch mất trung vị khoảng 100 giây (71–189), gồm cả thời gian người dùng duyệt cột mốc. Chi phí ước tính 11,35 USD cho 10 người.

### Lỗi phát hiện thêm

**Tiếp tục lộ trình sớm đặt buổi học vào giờ đã qua.** Cả 5 người bấm tiếp tục ngay trong buổi (P21–P25) đều gặp, tổng 24 buổi. Ví dụ P23 tiếp tục lúc 22:11 nhưng có 4 buổi xếp vào 18:00–20:00 cùng ngày, nên thành quá hạn ngay. Năm người không bấm tiếp tục không gặp lỗi này.

Đã sửa trong code ngày 23/12/2026, có test tái hiện; **chưa triển khai** và chưa sửa 24 buổi đã bị xếp sai trên máy chủ.

## KPI-4 theo tác vụ

| Tác vụ | Đạt | Thời gian trung vị (giây) | Nhanh nhất – chậm nhất | Lỗi |
|---|---:|---:|---:|---:|
| T1. Tạo tài khoản, khai báo giờ rảnh | 10/10 | 73,5 | 60–85 | 0 |
| T2. Tạo mục tiêu, xem lộ trình | 10/10 | 74,0 | 62–86 | 0 |
| T3. Xem bản nháp, áp dụng lịch | 10/10 | 173,0 | 129–222 | 4 |
| T4. Học một phiên, ghi điều vừa học | 8/10 | 251,0 | 188–662 | 0 |
| T5. Xử lý khi bận đột xuất | 10/10 | 70,0 | 60–92 | 0 |
| **Tổng** | **48/50** | **83,5** | 60–662 | **4** |

Thời gian T1–T5 do người quan sát bấm giờ. T4 của P29 (662 giây) và P30 (382 giây) vượt mốc dừng 6 phút, nên tính là không đạt theo [quy trình](../usability/protocol.md).

Cả 4 lỗi đều được ghi ở T3:

| Mã | Lỗi được ghi |
|---|---|
| P21 | Hết thời gian chờ ở bước 4 tạo lộ trình |
| P22 | Không thể xếp nhiệm vụ vào lộ trình ở bước 4 |
| P26 | Lỗi hiển thị phần cảnh báo mất tập trung |
| P29 | Có 36 nhiệm vụ chưa thể xếp lịch |

P22 và P29 vẫn tính là hoàn thành T3: người điều phối xác nhận lịch chính thức đã xuất hiện và còn sau khi tải lại.

## KPI-5 theo người

| Mã | Nhóm | Q1 | Q2 | Q3 | Q4 | Q5 | Q6 | Q7 | Q8 | Q9 | Q10 | SUS |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P21 | Người đi làm | 4 | 1 | 4 | 2 | 4 | 1 | 5 | 1 | 3 | 1 | 85,0 |
| P22 | Sinh viên | 4 | 1 | 4 | 1 | 4 | 2 | 3 | 2 | 5 | 1 | 82,5 |
| P23 | Sinh viên | 5 | 1 | 4 | 1 | 5 | 1 | 5 | 1 | 4 | 1 | 95,0 |
| P24 | Người đi làm | 5 | 1 | 4 | 1 | 4 | 1 | 4 | 5 | 3 | 1 | 77,5 |
| P25 | Người đi làm | 5 | 2 | 4 | 2 | 4 | 2 | 3 | 3 | 3 | 1 | 72,5 |
| P26 | Sinh viên | 5 | 1 | 5 | 2 | 4 | 1 | 4 | 1 | 4 | 2 | 87,5 |
| P27 | Sinh viên | 5 | 1 | 5 | 2 | 4 | 1 | 5 | 1 | 5 | 2 | 92,5 |
| P28 | Người đi làm | 5 | 1 | 5 | 1 | 5 | 1 | 5 | 1 | 5 | 2 | 97,5 |
| P29 | Ôn chứng chỉ | 5 | 1 | 4 | 2 | 5 | 1 | 5 | 1 | 5 | 2 | 92,5 |
| P30 | Ôn chứng chỉ | 5 | 1 | 5 | 1 | 5 | 1 | 5 | 1 | 5 | 2 | 97,5 |

SUS trung bình theo nhóm: ôn chứng chỉ 95,0 (2 người), sinh viên 89,4 (4 người), người đi làm 83,1 (4 người). Nhóm quá nhỏ để kết luận về khác biệt.

## Ý kiến mở

| Câu hỏi | Ý kiến | Người nêu |
|---|---|---|
| Hữu ích nhất | Lộ trình, lịch hợp với thời gian cá nhân | P21, P23, P25, P27, P30 |
| | Rõ ràng, linh hoạt khi bận | P26, P28, P29 |
| | AI hỏi lại khi chưa rõ | P22 |
| | Vừa quản lý lộ trình vừa có không gian học | P24 |
| Bối rối, mất thời gian | Xem lại lộ trình, bước 4 | P22, P26, P28, P29 |
| | Chờ AI tạo lộ trình | P25 |
| | Khi vào học | P21 |
| | Không có | P23, P24, P27, P30 |
| Muốn sửa | Tạo lộ trình nhanh hơn | P21, P22, P23, P25 |
| | Nhiệm vụ chưa xếp được lịch | P29 |
| | Không có | P24, P26, P27, P28, P30 |

## Việc nên ưu tiên

1. **Tốc độ tạo lộ trình:** 4/10 người muốn nhanh hơn và P21 gặp lỗi hết thời gian chờ.
2. **Nhiệm vụ không xếp được lịch:** P22 (8 nhiệm vụ) và P29 (36 nhiệm vụ), máy chủ xác nhận.
3. **Tiếp tục lộ trình sớm:** buổi học bị đặt vào giờ đã qua ở 5/5 người.
4. **Lỗi hiển thị cảnh báo mất tập trung:** P26 gặp, cần tái hiện để sửa.

Chỉ có máy tính, nên kết quả không cho biết các vấn đề trên điện thoại và máy tính bảng ở lần đo trước đã hết hay chưa. Cỡ mẫu nhỏ, bản dịch SUS chưa được thẩm định.

## Nguồn dữ liệu

- [results-vong-1-do-lai.csv](results-vong-1-do-lai.csv): 50 dòng, ghép P21–P25 từ file trong repo và P26–P30 từ file tải về; SUS chép từ Google Form.
- `Đánh giá trải nghiệm sử dụng FocusFlow — Vòng 1 (đo lại).csv`: 10 phản hồi gốc.
- Ghi chú của P26 và P29 bị hỏng dấu tiếng Việt trong file gốc và đã được khôi phục theo ngữ cảnh.
- [staging-kpi-rows-vong-1-do-lai.csv](staging-kpi-rows-vong-1-do-lai.csv) và [staging-kpis-vong-1-do-lai.json](staging-kpis-vong-1-do-lai.json): số liệu KPI-1 đến KPI-3 từ máy chủ.
- Lần đo trước (P01–P10) nằm riêng ở [summary.md](summary.md), không gộp vào đây.

Tính lại: `python3 scripts/usability/compute_metrics.py docs/testing/uat-sus-report/results-vong-1-do-lai.csv`
