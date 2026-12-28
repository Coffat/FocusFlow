# Mẫu báo cáo thực nghiệm người dùng (Template)

> **Ghi chú:** Đây là mẫu dùng lại cho các vòng đánh giá tiếp theo (Vòng 2 đã đo ngày 24/12/2026, xem [báo cáo](../../../docs_ute/07_minh_chung/tai_lieu_pdf/summary-vong-2.pdf)). Kết quả thực nghiệm **Vòng 1 đã hoàn thành (`n = 10`, `P21`–`P30`)** được lưu tại [docs_ute/07_minh_chung/tai_lieu_pdf/summary-vong-1-do-lai.pdf](../../../docs_ute/07_minh_chung/tai_lieu_pdf/summary-vong-1-do-lai.pdf) và báo cáo nộp [TC2.7_Bao-cao-thuc-nghiem-nguoi-dung.docx](../../../docs_ute/07_minh_chung/TC2.7_Bao-cao-thuc-nghiem-nguoi-dung.docx).

## Phương pháp

Điền thời gian, phiên bản/SHA mỗi vòng, thiết bị, điều kiện mạng, cách tuyển và đồng ý tham gia theo protocol.md.

## Người tham gia

Điền số người thật theo vòng, mã ẩn danh, nhóm mục tiêu; số rút lui/thiếu dữ liệu và lý do. Không chép dữ liệu mô phỏng vào đây.

## Kết quả

Chưa tính. Sau khi người điều phối nhập CSV thật theo results-template.csv:

```bash
python3 scripts/usability/compute_metrics.py path/to/real-observations.csv
```

TSR theo tác vụ/vòng; thời gian; lỗi; SUS và số bảng hỏi hợp lệ. Kiểm missing_tasks/missing_sus trước khi kết luận. Script chỉ kiểm cấu trúc, không xác nhận nguồn gốc người thật.

## Vấn đề và cải tiến

Điền quan sát → mức độ → issue → PR/SHA sửa → cách kiểm lại. Không bịa phát biểu người tham gia.

## So sánh trước–sau

Kết quả đã có ở [báo cáo Vòng 2](../../../docs_ute/07_minh_chung/tai_lieu_pdf/summary-vong-2.pdf). Cách viết: so TSR bằng điểm phần trăm, SUS bằng điểm; nêu khác biệt nhóm và tác vụ, không suy diễn nhân quả.

## Hạn chế

Cỡ mẫu nhỏ; bản dịch SUS chưa thẩm định; mức độ hỗ trợ; điều kiện môi trường; dữ liệu thiếu; các vấn đề chưa khắc phục.
