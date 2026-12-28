# Danh mục 12 hồ sơ minh chứng Rubric v2

Kiểm kê ban đầu ngày 04/12/2026; cập nhật mục 10 (minh chứng thực nghiệm người dùng Vòng 1 và Vòng 2) ngày 24/12/2026. “Có” chỉ xác nhận file tồn tại, không xác nhận đủ điều kiện Mức 4/5 hay chữ ký. Chưa xác minh quyền truy cập hội đồng, CI hoặc staging trong phiên kiểm kê ban đầu. Các ảnh ở thư mục khác không tự được tính thành minh chứng rubric-v2.

| STT | Hồ sơ bắt buộc (Mục 8 Rubric) | File / nguồn hiện có | Trạng thái và phần còn thiếu |
|---|---|---|---|
| 1 | Phiếu đăng ký và phân công | [Charter/SOW](../../docs_ute/01_charter_sow/) | Cần chữ ký; chưa xác minh phiếu đăng ký đúng mẫu |
| 2 | Sổ tiến độ có xác nhận GVHD | [Status reports](../../docs_ute/03_status_reports/) | Cần chữ ký; chưa xác minh bản ký |
| 3 | Cam kết sản phẩm và metric trước mốc 50% | [Phạm vi](../../docs_ute/01_charter_sow/FocusFlow_PhamVi.md) | Cần chữ ký; chưa xác minh ngày chốt và bản cam kết |
| 4 | Repo đủ lịch sử, hội đồng có quyền | [Coffat/FocusFlow](https://github.com/Coffat/FocusFlow) | Có URL và lịch sử local; thiếu xác minh quyền hội đồng |
| 5 | Nhật ký sử dụng AI | [AI usage log](../ai-usage-log.md) | Đã đối soát lịch sử Git/PR đến `24/12/2026` (commit `14d1a813`, 65/69 PR đã gộp, 147 commit); ghi nhận 10 lỗi/ảo giác AI đã sửa kèm SHA kiểm chứng trên `main` (đạt TC2.3 Mức 5) |
| 6 | SRS/SDD và sơ đồ thiết kế | [SRS](../srs/srs.md), [Architecture](../architecture/), [Deployment SVG](../architecture/images/deployment-diagram.svg) | Có sơ đồ theo code; chưa đối soát staging đã triển khai |
| 7 | Static analysis, secret scan, convention | [Quality harness](../engineering/harness-quality.md), [Security](security/) | Static local xanh; có scan local 15 findings và duplication report, chưa có CI scan sạch |
| 8 | Test plan, cases, code, coverage, defect log | [Test plan](../testing/test-plan.md), [Defects](../../docs_ute/07_minh_chung/tai_lieu_pdf/defect-log.pdf), backend/tests, frontend/e2e | Có một phần; thiếu coverage FE và kết quả CI cuối xanh |
| 9 | Pipeline, run/deploy history, URL staging | [Quality workflow](../../.github/workflows/quality.yml), [CD workflow](../../.github/workflows/deploy-staging.yml), [metadata GitHub](rubric-v2/github-metadata-2026-12-04.json) | Có CI/CD YAML; 0 deploy staging thành công theo API; chưa chạy workflow mới |
| 10 | Thực nghiệm: tác vụ, người thật, dữ liệu, metric, cải tiến | [Quy trình](../testing/usability/protocol.md), [Báo cáo Vòng 1](../../docs_ute/07_minh_chung/tai_lieu_pdf/summary-vong-1-do-lai.pdf), [Báo cáo Vòng 2](../../docs_ute/07_minh_chung/tai_lieu_pdf/summary-vong-2.pdf), [TC2.7](../../docs_ute/07_minh_chung/TC2.7_Bao-cao-thuc-nghiem-nguoi-dung.docx) | Đã có dữ liệu thật hai vòng và báo cáo TC2.7. Vòng 1 (23/12/2026, `P21`–`P30`): TSR `96,0%`, SUS `88,0`. Vòng 2 (24/12/2026, `P11`–`P20`): SUS `88,25`, TSR `100%`. `KPI-1..3` đạt ngưỡng ở cả hai vòng |
| 11 | Kiểm tra trùng lặp luận văn và TLTK ngoại ngữ | Chưa xác minh file phù hợp | Thiếu |
| 12 | Bài báo, giải thưởng, xác nhận sử dụng, sở hữu trí tuệ | Chưa xác minh file phù hợp | Thiếu |

Thu thập metadata (read-only):

```bash
bash scripts/evidence/collect.sh Coffat/FocusFlow
```

Kết quả vào artifacts/evidence, có source URL/run ID khi GitHub API truy cập được. Trạng thái UNAVAILABLE và số `null` có nghĩa chưa thu thập được, không phải 0 run/deploy/review. Artifact hết hạn cần chạy lại CI; không tạo báo cáo thay cho file đã mất. Đếm deployment thành công cần đọc statuses, không đếm mọi deployment record như lần deploy xanh.

Snapshot 04/12/2026 qua host github.com được ghim rõ ràng: 28 PR, 14 có review được gửi bởi người khác tác giả và không phải bot (50%); 10 tuần có commit, chưa có mốc kỳ để tính tỉ lệ; 0 deployment staging thành công. Chưa xác minh reviewer là thành viên thứ hai của nhóm. GitHub Environment list trả về rỗng; H4 chưa được cấu hình tại thời điểm kiểm. Những số này không chứng minh CI của working tree mới đã xanh.
