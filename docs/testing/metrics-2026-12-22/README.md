# Kiểm tra FocusFlow ngày 22/12/2026

## M2.12 và Cloudflare

Máy Mac ngoài VM Azure chạy LaunchAgent `com.focusflow.uptime` mỗi 60 giây trong phiên đăng nhập. Tệp `uptime.csv` là bản chụp của nhật ký tại `~/Library/Application Support/FocusFlow/Uptime/checks.csv`, bổ sung hàng tiêu đề. Thời gian dùng UTC. Mỗi lần kiểm tra gửi GET tới https://focusflow.coftech.dev/api/health, giới hạn 15 giây. HTTP 200 cùng ba trường JSON `status=healthy`, `database=ok`, `redis=ok` được tính là UP. Khi trạng thái thay đổi, bộ kiểm tra yêu cầu macOS hiển thị thông báo.

Tỷ lệ mẫu thành công bằng số dòng UP chia cho tổng số dòng dữ liệu. Mẫu trước khi DNS cập nhật có thể đi trực tiếp tới Azure. Thời gian máy ngủ, đăng xuất hoặc ngừng chạy không có dữ liệu. Khi đối chiếu mục tiêu 95%, cần ghi rõ độ bao phủ của phép đo trong toàn đợt thử nghiệm người dùng. Không suy ra uptime lịch sử từ các mẫu sau đợt thử nghiệm.

Cloudflare đã chuyển bản ghi A `focusflow.coftech.dev` sang Proxied. Ngày 22/12, trang chủ và API trả HTTP 200 qua điểm hiện diện SIN. API cũng trả HTTP 200 qua HKG. Header `cf-cache-status` của API là `DYNAMIC`.

## M2.11

Dữ liệu trong `planning.csv` lấy từ `tests.ai_evals.eval_runner` với bộ `golden_planning_18_goals.jsonl`, một lượt mỗi mục tiêu, tối đa ba mục tiêu đồng thời, chế độ `--live --e2e` qua gateway Cohub. Các trường thời gian tính bằng mili giây. Mỗi dòng tương ứng một mục tiêu. Giá trị 0 ở bước chưa chạy không đại diện cho độ trễ thực của bước đó.

Tính p50 và p95 bằng nội suy tuyến tính tại vị trí (n − 1) × p của dãy tăng dần, đánh số từ 0. `e2e_total_latency_ms` đo từ lúc bắt đầu làm rõ mục tiêu tới khi bước phân rã và kiểm định kết thúc hoặc báo lỗi. Không cộng các p95 riêng lẻ. `decomposer_passed_trials` và `judge_status` thể hiện hai kết quả riêng biệt.

M2.11 đặt ngưỡng hiển thị 60 giây. NFR-PERF-001 quy định ngân sách pipeline 55 giây cho tối đa 6 cột mốc và ngân sách mở rộng cho lộ trình dài. EVAL-07 có mục tiêu p95 ≤ 60 giây. Bộ đo cục bộ không bao gồm hàng đợi trên staging, SSE qua Cloudflare và thời gian trình duyệt hiển thị. EXP-19 đo hai tầng lập kế hoạch trên bộ tình huống khác, nên chênh lệch giữa hai đợt không thể quy hoàn toàn cho thay đổi thứ tự xử lý.

Lần đầu, p50 là 42,1 giây và p95 là 51,3 giây cho cả 18 lượt. Trong 15 lượt tạo được đề xuất, p95 là 51,4 giây. Nhóm 14 lượt thành công có tối đa 6 cột mốc đạt p95 48,3 giây. Kết quả chấm sư phạm gồm 10 PASSED, 1 NEEDS_REVIEW, 4 REVIEW_PENDING và 3 SKIPPED_NO_PROPOSAL.

Ba ca E13, E17 và E18 gặp lỗi gateway. Khi chạy lại tuần tự, cả ba dừng ở bước làm rõ mục tiêu vì gateway không có tài khoản khả dụng. Tệp `retry.csv` lưu riêng lần chạy lại. Không gộp các lượt lỗi nhanh này vào phân vị lần đầu. Trạng thái UP của API chỉ phản ánh các thành phần được kiểm tra, không bảo đảm dịch vụ LLM sẵn sàng.

## Đợt triển khai backend và đo bổ sung

Ngày 22/12/2026, backend trên Azure dùng image cục bộ `focusflow-backend:m211-d05b244859e9` dựng từ `ghcr.io/coffat/focusflow-backend:sha-ed6cc48fafd9`. Bốn tệp nguồn trong container khớp SHA-256 với `backend.sha256`. Không thay đổi frontend, migration, CI/CD hoặc cấu hình nhà cung cấp. Bản này chưa được đưa vào image GHCR, nên lần triển khai tự động tiếp theo có thể thay thế nó. Hai cổng backend-static và backend-tests đều qua. Kiểm thử gồm 1 ca perf, 1.614 ca khác đạt và 1 ca bỏ qua. Độ bao phủ 95,79% áp dụng cho các module được cấu hình trong cổng kiểm tra.

[UptimeRobot Free](https://dashboard.uptimerobot.com/monitors/805124651) kiểm tra HTTPS mỗi 5 phút. Khoảng 18 giờ 45 phút ngày 22/12/2026 (UTC+7), dashboard báo Up liên tục 11 phút 16 giây, 100%, 0 sự cố, lần kiểm tra gần nhất cách 6 giây. Thời lượng là khoảng từ lúc tạo monitor đến khi đọc dashboard, khác với tổng thời gian thử nghiệm người dùng. Dịch vụ không phụ thuộc vào máy Mac. LaunchAgent cũ đã ngừng và tệp cấu hình đã được di chuyển khỏi thư mục tự khởi chạy. Phần mô tả LaunchAgent ở đầu tài liệu áp dụng cho lần đo đầu tiên.

Đối chiếu lại dashboard ngày 25/12/2026: bộ lọc **Entire history** hiển thị 22–25/12/2026, uptime **100%**, **0 incidents** và **0m down**. Monitor đã chạy từ trước và xuyên suốt hai ngày thử nghiệm người dùng 23–24/12/2026; tại lúc kiểm tra, trạng thái là Up liên tục khoảng 2 ngày 18 giờ. Vì chu kỳ lấy mẫu là 5 phút, kết quả không loại trừ gián đoạn ngắn giữa các lần kiểm tra. Endpoint `/api/health` xác nhận API, PostgreSQL và Redis, không xác nhận gateway AI. Đây là quan sát trên dashboard, chưa xuất bản ghi sự kiện thô của UptimeRobot.

Hai loạt kiểm tra bổ sung sau triển khai được lưu riêng. Tệp `https-curl.csv` ghi 10/10 phản hồi 200 với database và redis cùng ok. Tệp `staging-after-deploy.csv` ghi 10/10 phản hồi 403 với Python urllib mặc định. Kiểm tra đối chiếu trả mã Cloudflare 1010 với User-Agent mặc định của urllib. Không thay đổi quy tắc Cloudflare và không gộp hai loạt này với số liệu UptimeRobot. Trong khoảng thay container có thể có gián đoạn ngắn giữa hai lần lấy mẫu.

## Ba ca lỗi gateway

CofHub ghi nhận HTTP 503 khi không còn tài khoản khả dụng cho Gemini Hydrogen. Tài khoản đang bật báo còn 0% cho các mức Hydrogen tại lúc kiểm tra. Backend dừng retry cùng lỗi này và chỉ xét mô hình dự phòng nếu được cấu hình rõ ràng. Staging vẫn dùng Gemini và không có mô hình dự phòng.

Tệp `sonnet.csv` lưu đợt kiểm tra độc lập bằng Sonnet 5.5 qua cùng gateway trên máy phát triển. Ba ca đều qua được gateway. E13 (14 cột mốc) và E17 (11 cột mốc) tạo được đề xuất, nhưng cả hai hết thời gian chấm sư phạm. E18 bị chặn vì 1.770 phút vượt quỹ 1.590 phút. Khi chạy lại E18, bộ kiểm định yêu cầu người học duyệt phạm vi thu hẹp. Không giả lập việc chấp thuận và không áp dụng lịch. Không dùng các lượt Sonnet để thay thế kết quả Gemini, xác nhận M2.11 trên staging hoặc tính lại chi phí EXP-19.
