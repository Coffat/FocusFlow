# Đề xuất cập nhật đặc tả: danh mục gói do admin quản lý

Người dùng đã yêu cầu và cho phép thêm bảng `billing_plan_versions` và cột
`payment_transactions.plan_snapshot` trong phiên làm việc này.

TODO(spec): SRS v1.3/OS-02 đang quy định giá, thời hạn và giới hạn Premium cố định.
Đề xuất mở rộng nghiệp vụ admin để điều chỉnh hai mã gói Premium hiện có: tên,
giá VND, số ngày, quota AI theo tháng, số lộ trình hoạt động và mô tả quyền lợi,
đồng thời cho phép tạm ngừng mở bán. Gói Free giữ nguyên.

- Mỗi lần lưu sinh một phiên bản mới, kiểm tra expected_version để tránh ghi đè.
- Admin xem diff và xác nhận trước khi lưu; ghi audit theo actor và version.
- Cấu hình áp dụng cho giao dịch mới. Giao dịch cũ (kể cả đang chờ thanh toán)
  giữ snapshot và số tiền ban đầu. Giao dịch legacy không có snapshot dùng chính
  sách cũ. Thanh toán, đối soát thủ công và reset quota dùng điều khoản đã mua.
- Quyền lợi bổ sung là nội dung hiển thị; không tạo quyền truy cập tính năng mới.
  Hạn mức AI và số lộ trình được kiểm soát bằng code.
- Thay đổi giá không gọi cổng thanh toán hoặc tự sửa giao dịch đã tạo.

Schema thực tế sau migration 0025 có 38 bảng. Đây là thay đổi đã được người dùng
cho phép; SRS/ADR và các ghi chú 37 bảng cần cập nhật riêng sau khi chốt đặc tả.

Cảnh báo admin phân biệt đã xem và đã khắc phục. Xác nhận đã xem lỗi Outbox/AI
lưu theo admin; không đổi trạng thái giao nhận hay xóa lịch sử lỗi. Xác nhận hàng
loạt chỉ bao gồm lỗi trước thời điểm snapshot đang xem.
