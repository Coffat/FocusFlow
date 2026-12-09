# Báo cáo bảo mật

Chưa có báo cáo CI sạch được lưu ở đây. Không dùng file viết tay thay kết quả scanner. Workflow quality có jobs `secrets`, `dependencies`, `duplication`, `build-images`; artifacts tương ứng là security-secrets, security-dependencies, duplication, security-image-backend/frontend.

Đã chạy local gitleaks 8.24.2 full history: **15 findings / 184 commits**, giá trị được redact; xem gitleaks-local-summary-2026-12-04.json. Đã chạy jscpd 4.0.5 trên frontend/src và backend/src, xem jscpd-local-summary-2026-12-04.json. Đây là summary trích từ output thực tế, không phải artifact CI sạch. Báo cáo gốc ở artifacts/ và /tmp của phiên; cần lưu artifact CI thật sau khi merge.

Sau lần chạy thật, tải artifact, ghi run ID/SHA/ngày và kết luận chính xác. Gitleaks quét toàn lịch sử và redact giá trị. Secret thật trong commit lịch sử vẫn làm gate fail kể cả đã rotate; không thêm allowlist để che chúng. H1/H2 cần nhóm xử lý rotate và quyết định remediation lịch sử riêng, không tự rewrite Git.

| Báo cáo | Run ID | Ngày | Trạng thái |
|---|---|---|---|
| Gitleaks SARIF | Chưa có | — | Chưa chạy workflow mới |
| pip-audit JSON | Chưa có | — | Chưa chạy workflow mới |
| pnpm audit JSON | Chưa có | — | Chưa chạy workflow mới |
| Trivy backend/frontend JSON | Chưa có | — | Chưa chạy workflow mới |
| jscpd JSON/HTML | Chưa có | — | Chỉ báo cáo, chưa đo |
