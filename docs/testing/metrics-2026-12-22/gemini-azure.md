# Đo lại Gemini Hydrogen trên Azure ngày 22/12/2026

Chạy tests.ai_evals.eval_runner ở chế độ live E2E trong container tạm trên VM Azure, dùng image focusflow-backend:m211-d05b244859e9 và cấu hình Gemini của staging. Hai đợt gồm E13, E17, E18 và 15 mục tiêu còn lại từ golden_planning_18_goals.jsonl. Mỗi mục tiêu một lượt, tối đa ba mục tiêu đồng thời. Kết quả local và Sonnet được giữ riêng. Không ghi lịch vào tài khoản người học.

- Có 18/18 đề xuất và 0 lượt lỗi gateway ở các bước lập kế hoạch. Phân vị tính bằng nội suy tuyến tính trên thời gian từng lượt trong gemini-azure.csv.
- Cả bộ có p50 44,3 giây, p95 52,0 giây. Riêng các lượt tạo được đề xuất có p95 52,0 giây. Nhóm thành công có tối đa 6 cột mốc gồm 18 lượt, p95 52,0 giây.
- Chấm sư phạm gồm 10 đạt, 2 cần xem lại, 6 chờ chấm và 0 không có đề xuất.
- Kết quả này không đo thời gian hàng đợi, truyền SSE qua Cloudflare và hiển thị trong trình duyệt. Không thay thế EXP-19 hay cập nhật ước tính chi phí.
- UptimeRobot ghi nhận 100% trong 41 phút 45 giây đầu với 0 sự cố. Khoảng đo độc lập với hai đợt chạy AI.
