> Cập nhật QA 13/12/2026: bộ testcase, manifest dọn test và kết quả thực thi hiện hành ở [README kiểm thử](README.md). Các số liệu trong hướng dẫn cũ không thay thế bằng chứng của lần chạy mới.

# Kế hoạch kiểm thử FocusFlow

Phạm vi chấm theo [Rubric CNPM v2](../Rubric_Do_An_Mon_Hoc_CNPM_v2.docx.md). Nguồn yêu cầu nghiệp vụ là [SRS v1.3](../srs/srs-v1.3.md). Các ca dưới đây áp dụng cho từng PR trong đợt cải tiến. Ghi kết quả thực thi cùng SHA của PR vào hồ sơ kiểm thử.

| Tầng | Phạm vi | Bằng chứng |
|---|---|---|
| Unit | Invariant domain, trạng thái UI, xử lý lỗi, timezone và ranh giới thời lượng | Pytest và Vitest |
| Integration | API, IDOR/RBAC, PostgreSQL, Redis, giao dịch và Outbox | JUnit và log CI |
| AI eval offline | DAG, Mode A/B, schema output và vòng đời quota | JSON báo cáo golden eval |
| E2E và a11y | Hành trình người học/quản trị trên trình duyệt, focus, độ tương phản và layout | Playwright trace và báo cáo a11y |
| UAT | Hai vòng trên môi trường HTTPS với người dùng mục tiêu | Phiếu ẩn danh, TSR, SUS và đối chiếu trước/sau |

## Ma trận kiểm chứng

| Hạng mục | Tiêu chí chấp nhận cần kiểm | Rubric | Ca hoặc bằng chứng |
|---|---|---|---|
| Lịch rảnh và Calendar | Ca xuyên ngày chồng nhau bị từ chối, lịch FocusFlow chuyên dụng không tự tạo busy | TC2.2, TC2.5 | BUG-W4-01, BUG-W4-04 |
| Phiên học, task và lịch quá hạn | Giữ ngày học khi cảnh báo, miễn trừ ca còn chạy, dọn block khi task về backlog, chặn thời lượng khai vượt | TC2.2, TC2.5 | BUG-W4-02, BUG-W4-03, BUG-W4-05 |
| Dashboard | Hiển thị đang tải, thất bại có nút thử lại, kết quả trống có hướng dẫn riêng | TC2.2, TC2.5 | BUG-W4-06 |
| Micro-Stepping | Preview chốt quota đúng một lần, chỉ Apply mới thay đổi task và DAG, IDOR trả 404 | TC2.2, TC2.5 | Kịch bản cần bổ sung cùng PR tính năng |
| Xóa tài khoản | Xác nhận mật khẩu và điều kiện thanh toán, thu hồi phiên, vô hiệu lịch ngoài, xử lý dữ liệu theo phạm vi đã duyệt | TC2.2, TC2.5 | Kịch bản cần bổ sung cùng PR tính năng |
| Reset Ritual | Chỉ cập nhật trạng thái và ngân sách sau Apply; kiểm tra lần đặt lại trong cùng tuần | TC2.2, TC2.5 | Kịch bản cần bổ sung cùng PR tính năng |
| What-if | Mô phỏng 0 quota, lưu DRAFT, lịch hiện hành chỉ đổi khi Apply thành công | TC2.2, TC2.5 | Kịch bản cần bổ sung cùng PR tính năng |
| Admin Users | Kiểm tra RBAC, khóa tài khoản và thu hồi phiên, tính quota cả lượt đã giữ | TC2.2, TC2.5 | Kịch bản cần bổ sung cùng PR tính năng |
| Phát hành | Health và luồng chính qua HTTPS, ghi nhận lần deploy và thử rollback | TC2.6 | Log deploy và smoke trên VPS |
| UAT | Tối thiểu 10 người dùng mục tiêu, TSR ≥ 90%, SUS ≥ 80; có cải tiến và đo lại | TC2.7 | Hai vòng kiểm thử có biên bản |

## Điều kiện vào và ra

- Vào kiểm thử khi PR nêu yêu cầu, ca nghiệp vụ, dữ liệu chuẩn bị, SHA và cấu hình mock hoặc nhà cung cấp thực.
- Ra kiểm thử khi các gate liên quan xanh, lỗi cản trở demo đã đóng, coverage nhánh của ba module lõi ≥ 95% và các ca E2E chính hoàn thành.
- Trước UAT, dùng dữ liệu thử nghiệm và thử đủ hành trình với cấu hình sẽ công bố. Dùng mã người tham gia và mã tác vụ để ghép trước/sau.
- Báo cáo TSR bằng số tác vụ hoàn thành chia số tác vụ đã thử. Ghi 10 câu SUS theo thang 1–5, tính tổng điểm sau hiệu chỉnh câu lẻ/chẵn rồi nhân 2,5. Báo số người tham gia từng vòng, các lỗi còn mở và cấu hình AI đã sử dụng.

Đối chiếu ca đã thực thi tại [nhật ký lỗi](defect-log.md) và chạy các lệnh từ [Harness Engineering](../engineering/harness-quality.md).
