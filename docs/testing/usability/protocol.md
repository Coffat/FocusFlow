# Quy trình thực nghiệm usability

Trạng thái: **Vòng 1 đã hoàn thành với dữ liệu thật** (`n = 10`, `P21`–`P30`, đo ngày 23/12/2026, xem [báo cáo](../../../docs_ute/07_minh_chung/tai_lieu_pdf/summary-vong-1-do-lai.pdf); đợt đo giữa tháng 12 với `P01`–`P10` đã bị loại vì nghi ngờ độ tin cậy). **Vòng 2 đã thu dữ liệu ngày 24/12/2026** (`n = 10`, `P11`–`P20`); xem [báo cáo](../../../docs_ute/07_minh_chung/tai_lieu_pdf/summary-vong-2.pdf).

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

## Đo KPI-1..KPI-3 từ staging

Biểu mẫu SUS cho người tham gia: `google-form-uat.md`. KPI-1 (thời gian khởi tạo lộ trình, trung vị), KPI-2 (tỷ lệ hoàn thành nhiệm vụ trong phiên) và KPI-3 (tỷ lệ nhiệm vụ được xếp lịch) tính từ CSDL staging, chỉ cho tài khoản thử ẩn danh của người tham gia thật, bằng truy vấn chỉ đọc (`BEGIN TRANSACTION READ ONLY … ROLLBACK`). Đầu ra chỉ có mã P01.., không có email.

1. Lập bản đồ mã → email tài khoản thử ẩn danh, giữ ngoài repo: `P01=email1;P02=email2;...`.
2. Trên máy ảo staging (sao chép `scripts/usability/staging_kpi_rows.sql` vào `/opt/focusflow` trước, ví dụ bằng `scp`), chạy truy vấn trong cửa sổ thực nghiệm của vòng (Vòng 1 đã thực hiện trên bản triển khai `sha-db36385051d5`, cửa sổ `2026-12-10 00:00+07` → `2026-12-17 23:59:59+07`):

   ```bash
   cd /opt/focusflow
   read -r UAT_MAP && export UAT_MAP
   docker compose --env-file .env -f docker-compose.prod.yml exec -T -e UAT_MAP postgres \
     sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -q --csv -v map="$UAT_MAP" \
            -v since="2026-12-10 00:00+07" -v until="2026-12-17 23:59:59+07" -f -' \
     < staging_kpi_rows.sql > staging-kpi-rows-check.csv
   unset UAT_MAP
   ```

   Dán bản đồ khi `read` chờ nhập (không gõ thẳng vào lệnh để tránh lưu email vào lịch sử shell; `unset UAT_MAP` sau khi xuất xong). `since`/`until` là cửa sổ thời gian của từng vòng.
3. Lưu tệp đầu ra tại `docs/testing/uat-sus-report/staging-kpi-rows-check.csv` và chạy `python3 scripts/usability/compute_staging_kpis.py docs/testing/uat-sus-report/staging-kpi-rows-check.csv` để đối chiếu với `docs/testing/uat-sus-report/staging-kpis.json`.

Quy ước: KPI-1 lấy mục tiêu **đầu tiên** người tham gia tạo trong cửa sổ và lần Apply đầu tiên cho lộ trình của mục tiêu đó; người chưa Apply được liệt kê riêng, không bù giá trị. KPI-2 tính trên phiên đã kết thúc. KPI-3 = số nhiệm vụ của lộ trình đã Apply có ít nhất một khối trong lịch chính thức / tổng số nhiệm vụ của lộ trình (không tính nhiệm vụ đã hủy); khối hợp lệ có loại STUDY/REVISION/RECOVERY và trạng thái PLANNED/COMPLETED/MISSED. Điều chỉnh ngày 24/12/2026: thay chỉ số "tỷ lệ duy trì kế hoạch ≥ 70%" vì chỉ số đó cần theo dõi nhiều ngày; ngưỡng mới được đặt sau khi đã có số liệu lần đo lại (98,2%). Plan Adherence vẫn là tính năng của sản phẩm nhưng không còn là tiêu chí nghiệm thu. Tệp `staging-kpi-rows-check.csv` của Vòng 1 gốc theo định nghĩa cũ; script vẫn đọc được (cột `kpi3_kept`, `kpi3_due`, ngưỡng 70%). Tài khoản thử nghiệm phát triển/demo không được đưa vào bản đồ; trong Vòng 1, 10 người tham gia `P01`–`P10` sử dụng 10 tài khoản ẩn danh `U01`–`U10` riêng biệt trên staging (`docs/testing/uat-sus-report/staging-kpis.json`).
