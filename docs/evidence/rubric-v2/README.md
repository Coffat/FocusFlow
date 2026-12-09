# Ảnh minh chứng — chờ người phụ trách cung cấp

Chưa có ảnh trong gói này. Người phụ trách chụp ảnh thật sau khi hành động xảy ra; che secret và PII, giữ URL/run ID và thời gian để đối soát.

| Số | Tên file dự kiến | Nội dung cần có | Trạng thái |
|---|---|---|---|
| 01 | 01-pipeline.png | CI cuối trên main, SHA, toàn bộ jobs | Thiếu |
| 02 | 02-coverage.png | Coverage BE/FE và run ID | Thiếu |
| 03 | 03-staging.png | HTTPS staging và luồng chính | Thiếu |
| 04 | 04-monitor.png | UptimeRobot URL/monitor và cảnh báo thử | Thiếu |
| 05 | 05-rollback.png | Deployment trước/sau, job rollback thành công | Thiếu |

Không tạo ảnh mô phỏng pipeline, chữ ký, phản hồi hoặc monitor.

## Kiểm chứng local sau quyết định UNPRICED

[local-validation-2026-12-04.json](local-validation-2026-12-04.json): backend static xanh; frontend 958 test + lint/build xanh; backend 1244 passed/11 failed vì PostgreSQL/Redis chưa có; coverage 3 module 95.45%. Migration 0022 mới kiểm SQL offline; không phải deployment hoặc bằng chứng CI.
