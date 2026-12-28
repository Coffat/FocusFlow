# Báo cáo kiểm thử gốc của CI ngày 25/12/2026

Tải nguyên trạng từ artifact của [run 51729435325](https://github.com/Coffat/FocusFlow/actions/runs/51729435325), commit `46b73c31` trên `main`. Đây là nguồn số liệu CI của `TC2.5_Ho-so-kiem-thu.pdf`.

| Tệp | Nội dung | Kết quả |
|---|---|---|
| `backend-quality/backend.xml` | JUnit unit test và AI eval | 1.805 đạt, 1 bỏ qua |
| `backend-quality/backend-perf.xml` | JUnit test hiệu năng chạy riêng | 1 đạt |
| `backend-quality/coverage.xml` | Độ phủ 3 module lõi | 95,96% gộp; câu lệnh 97,5%, nhánh 92,5% |
| `backend-quality/ai-eval.json`, `ai-eval-v2.json` | Golden eval offline | v1: 223/223; v2: 120 kịch bản |
| `playwright-report/` | E2E | 39/39 đạt trong 10 tệp |

Không có trong artifact của CI: báo cáo test frontend (chỉ có trong log), test tích hợp đầy đủ và độ phủ toàn backend.

Kiểm tra tính toàn vẹn, chạy trong thư mục này: `shasum -a 256 -c SHA256SUMS`
