# Dữ liệu khảo sát nhu cầu

`mo-phong-tham-chieu-30.csv` là **dữ liệu mô phỏng**, đã gắn `MO_PHONG_KHONG_PHAI_PHAN_HOI_THAT` trên từng dòng. Chỉ dùng tham chiếu kỹ thuật, không dùng làm minh chứng TC1/TC2.7, không nộp vào Form như phản hồi thật và không cộng vào số người khảo sát.

Phản hồi thật phải được người điều phối xuất riêng: `khao-sat-thuc-YYYY-MM-DD.csv`. Chỉ lưu bản đã ẩn danh; ghi ngày xuất, Form nguồn, cách tuyển và tiêu chí loại trùng. Phản hồi thật đã xuất: `khao-sat-thuc-2026-12-18.csv` (Form Q01–Q11, 2 đợt 03–04/12/2026 và 18/12/2026, 24 phiếu, 0 phiếu trùng toàn bộ câu trả lời, không có cột định danh). Số phiếu thấp hơn ngưỡng cam kết 30 (M1.1). Kết quả tổng hợp và Hình 1.1–1.4 nằm ở Mục 1.3.3 của báo cáo `docs_ute/04_bao_cao/BaoCao-FocusFlow.docx`; script vẽ hình: `docs_ute/04_bao_cao/hinh/src/hinh-1-x-khao-sat-nhu-cau.py`. TODO: ghi kênh mời tham gia.

Bộ câu gốc Q01–Q11 trong `google-form-questions.md` đã được đối soát 1:1 với Google Form thật vào ngày `2026-12-18` (1 trang duy nhất, 10 câu trắc nghiệm chọn một bắt buộc Q01–Q10 và 1 câu đoạn văn tùy chọn Q11), kèm ánh xạ cột CSV `Q01_nhom`–`Q11_tinh_huong`. `mo-phong-tham-chieu-30.csv` chỉ là dữ liệu mô phỏng tham chiếu kỹ thuật khớp với bộ phương án đã đối soát, không thay thế phản hồi thật.
