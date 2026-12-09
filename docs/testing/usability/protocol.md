# Quy trình thực nghiệm usability

Trạng thái: bộ công cụ chuẩn bị, chưa có kết quả thực nghiệm.

Mục tiêu: quan sát khả năng hoàn thành chu trình mục tiêu → lộ trình → lịch → học → thích ứng. Tuyển 10–12 người tự học có mục tiêu/kỳ thi cụ thể, có thể dùng web và tự nguyện tham gia; chia hai vòng 5–6 người khác nhau. Loại trừ thành viên phát triển và người đã được hướng dẫn thao tác trước. Ghi nhóm mục tiêu và kinh nghiệm công cụ ở dạng tổng hợp, không lưu tên, email, số điện thoại trong bộ dữ liệu.

Mỗi phiên online 30–40 phút: đồng ý tham gia (3 phút), 5 tác vụ think-aloud (25–30 phút), SUS và hỏi mở (5 phút). Dùng tài khoản thử riêng, dữ liệu học tập không nhạy cảm. Không yêu cầu chia sẻ màn hình khi nhập mật khẩu; chỉ ghi âm/hình khi có đồng ý riêng. Người điều phối không gợi ý nút bấm; nếu phải trợ giúp để hoàn thành, ghi success=0 và mô tả trợ giúp. Lỗi hệ thống vẫn được ghi, không loại các ca thất bại để tăng điểm.

Định nghĩa chốt trước khi thu thập:

- `success`: 1 nếu hoàn thành tiêu chí quan sát trong tasks.md mà không trợ giúp; 0 khi hết thời gian, bỏ cuộc, sai trạng thái hoặc cần trợ giúp.
- `time_sec`: từ lúc đọc xong yêu cầu đến khi thành công hoặc dừng; ghi cả ca thất bại.
- `errors`: số thao tác sai, lỗi validation hoặc lỗi hệ thống cản trở; ghi loại vào notes, không ghi PII.
- TSR = số tác vụ thành công / số tác vụ đã ghi nhận × 100. Mỗi người phải có đủ T1–T5; nếu thiếu, công khai số thiếu và lý do, chưa kết luận đạt ngưỡng.
- SUS: một bảng hỏi 10 câu sau cả phiên, tính một lần/người/vòng; báo n hợp lệ, không bù câu thiếu.
- Mục tiêu TSR ≥90%, SUS trung bình ≥80. Đây là ngưỡng nghiệm thu, chưa phải kết quả.

Vòng 1: thu dữ liệu, phân loại 3–5 vấn đề lớn nhất, liên kết issue/PR sửa. Vòng 2: người mới, cùng tác vụ và thiết bị tương đương; ghi SHA/version triển khai mỗi vòng. So sánh mô tả TSR (điểm phần trăm), SUS (điểm), thời gian và lỗi; cỡ mẫu nhỏ và nhóm khác nhau không cho phép khẳng định quan hệ nhân quả.

Người tham gia dùng mã P01..Pnn, không tái sử dụng mã cho người khác. Lưu đồng ý tách khỏi dữ liệu quan sát; người điều phối giữ quyền truy cập và xóa ghi hình sau khi đối soát nếu có. Cho phép rút lui; ghi số quan sát bị rút, không điền thay. Mọi dữ liệu mô phỏng thuộc FIXTURE và không được gộp vào báo cáo thật.
