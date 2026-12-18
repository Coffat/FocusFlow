# Đặc tả bộ câu hỏi Google Form — Khảo sát nhu cầu FocusFlow

- **URL Form gốc**: https://docs.google.com/forms/d/e/1FAIpQLSfK5X3u0ooNahgVA15LJ8YreF_N0Fkh3aq1B0E73ecLOuHh6A/viewform
- **Ngày đối soát trực tiếp với Form đang hoạt động**: `2026-12-18`
- **Cấu trúc Form**: 1 trang duy nhất (single-page), không phân nhánh điều kiện. Gồm **11 câu hỏi**: 10 câu bắt buộc (`*`, câu `01`–`10`, dạng trắc nghiệm chọn một / Radio) và 1 câu không bắt buộc (câu `11`, dạng đoạn văn / Paragraph).

## Tiêu đề và mô tả Form (nguyên văn)

**Tiêu đề:**
> Khảo sát thói quen tự học và nhu cầu lập kế hoạch | FocusFlow

**Mô tả:**
> Khảo sát này phục vụ đồ án FocusFlow về quản lý việc tự học. Bạn trả lời theo trải nghiệm của mình trong 4 tuần gần đây. Thời gian khoảng 3–4 phút. Việc tham gia là tự nguyện. Nhóm không yêu cầu họ tên, email hoặc mã sinh viên và chỉ báo cáo kết quả tổng hợp. Mỗi người vui lòng gửi một lần.

## Bảng ánh xạ cột CSV

| Câu | Tên cột CSV | Loại câu hỏi | Bắt buộc |
| --- | --- | --- | --- |
| 01 | `Q01_nhom` | Radio (chọn một) | Có (`*`) |
| 02 | `Q02_so_ngay_tu_hoc` | Radio (chọn một) | Có (`*`) |
| 03 | `Q03_lap_ke_hoach` | Radio (chọn một) | Có (`*`) |
| 04 | `Q04_bo_doi_buoi` | Radio (chọn một) | Có (`*`) |
| 05 | `Q05_tro_ngai` | Radio (chọn một) | Có (`*`) |
| 06 | `Q06_cong_cu` | Radio (chọn một) | Có (`*`) |
| 07 | `Q07_muc_dap_ung` | Radio (chọn một) | Có (`*`) |
| 08 | `Q08_uu_tien` | Radio (chọn một) | Có (`*`) |
| 09 | `Q09_san_sang_thu_7_ngay` | Radio (chọn một) | Có (`*`) |
| 10 | `Q10_yeu_to_ai` | Radio (chọn một) | Có (`*`) |
| 11 | `Q11_tinh_huong` | Paragraph (đoạn văn) | Không |

## Toàn văn 11 câu hỏi và phương án trả lời

### Câu 01 (`Q01_nhom`)
- **Câu hỏi**: `01. Hiện tại bạn thuộc nhóm nào?`
- **Loại**: Radio (chọn một) — **Bắt buộc (`*`)**
- **Phương án**:
  1. `Sinh viên năm 1–2`
  2. `Sinh viên năm 3 trở lên`
  3. `Người đã đi làm`
  4. `Nhóm khác`

### Câu 02 (`Q02_so_ngay_tu_hoc`)
- **Câu hỏi**: `02. Trong 4 tuần gần đây, trung bình mỗi tuần bạn tự học bao nhiêu ngày ngoài giờ lên lớp hoặc giờ làm?`
- **Loại**: Radio (chọn một) — **Bắt buộc (`*`)**
- **Phương án**:
  1. `0 ngày`
  2. `1–2 ngày`
  3. `3–4 ngày`
  4. `5–7 ngày`

### Câu 03 (`Q03_lap_ke_hoach`)
- **Câu hỏi**: `03. Bạn thường lập kế hoạch trước cho việc tự học ở mức nào?`
- **Loại**: Radio (chọn một) — **Bắt buộc (`*`)**
- **Phương án**:
  1. `Không bao giờ`
  2. `Hiếm khi`
  3. `Thỉnh thoảng`
  4. `Thường xuyên`
  5. `Luôn luôn`
  6. `Không có hoạt động tự học trong 4 tuần qua`

### Câu 04 (`Q04_bo_doi_buoi`)
- **Câu hỏi**: `04. Trong 4 tuần gần đây, bạn đã bỏ hoặc dời bao nhiêu buổi tự học đã lên lịch?`
- **Loại**: Radio (chọn một) — **Bắt buộc (`*`)**
- **Phương án**:
  1. `0 buổi`
  2. `1–2 buổi`
  3. `3–5 buổi`
  4. `6 buổi trở lên`
  5. `Tôi không lên lịch tự học trong thời gian này`

### Câu 05 (`Q05_tro_ngai`)
- **Câu hỏi**: `05. Khi tự học, trở ngại lớn nhất của bạn là gì?`
- **Loại**: Radio (chọn một) — **Bắt buộc (`*`)**
- **Phương án**:
  1. `Không biết nên bắt đầu hoặc học tiếp nội dung nào`
  2. `Khó sắp xếp thời gian học`
  3. `Khó duy trì hoặc quay lại sau khi gián đoạn`
  4. `Khó biết mình đã tiến bộ tới đâu`
  5. `Khó tìm tài liệu phù hợp`
  6. `Tôi không gặp trở ngại đáng kể`
  7. `Khác / Chưa đủ trải nghiệm để đánh giá`

### Câu 06 (`Q06_cong_cu`)
- **Câu hỏi**: `06. Bạn chủ yếu dùng gì để quản lý việc tự học?`
- **Loại**: Radio (chọn một) — **Bắt buộc (`*`)**
- **Phương án**:
  1. `Sổ tay hoặc giấy`
  2. `Lịch điện tử`
  3. `Ứng dụng tác vụ hoặc ghi chú`
  4. `Bảng tính`
  5. `Chatbot AI`
  6. `Tôi không dùng công cụ`
  7. `Khác`

### Câu 07 (`Q07_muc_dap_ung`)
- **Câu hỏi**: `07. Cách quản lý hiện tại đáp ứng nhu cầu của bạn ở mức nào?`
- **Loại**: Radio (chọn một) — **Bắt buộc (`*`)**
- **Phương án**:
  1. `1 – Hoàn toàn không đáp ứng`
  2. `2 – Ít đáp ứng`
  3. `3 – Đáp ứng một phần`
  4. `4 – Đáp ứng khá tốt`
  5. `5 – Đáp ứng rất tốt`
  6. `Chưa có cách quản lý để đánh giá`

### Câu 08 (`Q08_uu_tien`)
- **Câu hỏi**: `08. Nếu chỉ chọn một hỗ trợ, bạn ưu tiên tính năng nào?`
- **Loại**: Radio (chọn một) — **Bắt buộc (`*`)**
- **Phương án**:
  1. `Chia mục tiêu thành từng bước học`
  2. `Sắp lịch dựa trên thời gian rảnh`
  3. `Đề xuất cách điều chỉnh khi bỏ lỡ buổi học`
  4. `Xem tiến độ so với mục tiêu`
  5. `Gợi ý tài liệu phù hợp`
  6. `Tôi không cần các hỗ trợ trên`
  7. `Khác`

### Câu 09 (`Q09_san_sang_thu_7_ngay`)
- **Câu hỏi**: `09. Giả sử FocusFlow cho phép nhập mục tiêu và thời gian rảnh, sau đó đề xuất lộ trình và lịch để bạn xem, sửa hoặc áp dụng. Nếu có bản dùng thử, bạn có sẵn sàng thử trong 7 ngày không?`
- **Loại**: Radio (chọn một) — **Bắt buộc (`*`)**
- **Phương án**:
  1. `Chắc chắn không`
  2. `Có lẽ không`
  3. `Chưa quyết định`
  4. `Có lẽ có`
  5. `Chắc chắn có`

### Câu 10 (`Q10_yeu_to_ai`)
- **Câu hỏi**: `10. Nếu công cụ dùng AI để đề xuất kế hoạch, điều gì ảnh hưởng nhiều nhất đến quyết định sử dụng của bạn?`
- **Loại**: Radio (chọn một) — **Bắt buộc (`*`)**
- **Phương án**:
  1. `Đề xuất phù hợp với mục tiêu và trình độ`
  2. `Giải thích được vì sao đưa ra đề xuất`
  3. `Có thể chỉnh sửa hoặc từ chối đề xuất`
  4. `Cách công cụ sử dụng dữ liệu của tôi`
  5. `Chi phí sử dụng`
  6. `Tôi không muốn dùng AI cho việc này`
  7. `Chưa rõ / Khác`

### Câu 11 (`Q11_tinh_huong`)
- **Câu hỏi**: `11. Nếu muốn, hãy kể một tình huống gần đây khiến bạn phải đổi hoặc bỏ kế hoạch tự học. Một công cụ có thể giúp gì trong tình huống đó?`
- **Loại**: Paragraph (đoạn văn tự do) — **Không bắt buộc**
