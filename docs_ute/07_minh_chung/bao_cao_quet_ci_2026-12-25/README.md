# Báo cáo quét gốc của CI ngày 25/12/2026

Tải nguyên trạng từ artifact của [run 51729435325](https://github.com/Coffat/FocusFlow/actions/runs/51729435325), commit `46b73c31` trên `main`. Đây là nguồn số liệu của `TC2.4_Bao-cao-chat-luong-ma-nguon.pdf`.

| Thư mục | Công cụ | Kết quả |
|---|---|---|
| `security-secrets/` | gitleaks 8.24.2 | 0 phát hiện trên 182 commit, áp dụng danh sách ngoại lệ trong `.gitleaks.toml` |
| `security-dependencies/` | pip-audit, pnpm audit | 0 lỗ hổng trên 102 gói Python và 29 gói frontend |
| `security-image-backend/`, `security-image-frontend/` | Trivy | 0 lỗ hổng CRITICAL/HIGH đã có bản vá |
| `duplication/` | jscpd 4.0.5 | 2,89% dòng trùng, 411 cụm; mở `html/index.html` để xem |

Kiểm tra tính toàn vẹn, chạy trong thư mục này: `shasum -a 256 -c SHA256SUMS`
