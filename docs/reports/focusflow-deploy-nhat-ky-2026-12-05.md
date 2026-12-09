# Nhật ký triển khai FocusFlow trên Azure

Cập nhật 05/12/2026. Trạng thái: đang chuẩn bị, chưa tạo VM, chưa deploy ứng dụng.

## 1. Domain và DNSSEC

Cloudflare hiển thị `coftech.dev is protected with DNSSEC`. Nameserver là `jihoon.ns.cloudflare.com` và `ursula.ns.cloudflare.com`. SSL/TLS Full (strict) và Always Use HTTPS đã được bật trong lần kiểm tra trước.

## 2. Cảnh báo ngân sách

Ngân sách `focusflow-monthly-budget` đặt cho toàn subscription, 50 USD mỗi tháng; email nhận cảnh báo `vut210225@gmail.com` khi chi phí thực tế đạt 25, 40 và 50 USD. Hết hạn 28/01/2027. Cảnh báo không tự tắt tài nguyên hoặc ngăn phát sinh chi phí.

## 3. Chuẩn bị máy chủ

Đã mở Azure > Virtual Machines > Create và chuẩn bị biểu mẫu:

| Thông số | Giá trị | Giải thích |
|---|---|---|
| Subscription | Azure for Students | Dùng subscription của sinh viên |
| Resource group | rg-focusflow-staging | Nhóm có sẵn; đã chọn lại trong danh sách |
| Tên | focusflow-staging | Máy dự kiến cho môi trường staging |
| Vùng | East Asia | Nằm trong danh sách vùng được policy cho phép |
| Hệ điều hành | Ubuntu Server 24.04 LTS x64 Gen2 | Hệ điều hành cho Docker và ứng dụng |
| Cỡ VM | Standard B2als_v2, 2 vCPU, 4 GiB | Portal báo 0,0526 USD/giờ, tương đương khoảng 38,40 USD/tháng cho compute chạy liên tục |
| Ổ đĩa | 64 GiB Standard SSD LRS | Có chi phí riêng ngoài giá compute |
| Đăng nhập | deploy, SSH Ed25519 | Azure dự kiến tạo cặp khóa focusflow-staging-key khi tạo VM |
| Cổng vào | HTTP 80, HTTPS 443, SSH 22 | Trang review cảnh báo SSH mở Internet; cần thu hẹp IP sau hoặc trước tạo |
| Cloud-init | Đã nhập bản cấu hình cho staging-focusflow.coftech.dev | Dự kiến cài Docker, Caddy, UFW, fail2ban, 2GB swap và cron; chưa chạy thật |

Azure hiển thị subscription credit áp dụng cho giá máy; ổ đĩa, IP, lưu lượng và các dịch vụ khác có thể phát sinh thêm. Budget không phải hard cap. Azure review còn hiển thị điều khoản Marketplace và ủy quyền tính phí theo phương thức thanh toán; cần người dùng xác nhận tại thời điểm tạo. Chưa tạo máy hoặc khóa, chưa có IP thực.

Màn hình review đã được chụp để kiểm tra trong phiên, nhưng ảnh chưa được đưa vào báo cáo này. Các bước trước đây không có ảnh chụp lưu lại; không thể tái tạo ảnh lịch sử và xem như ảnh lúc thao tác.

## 4. Các việc sau khi tạo máy

1. Giữ an toàn khóa riêng `.pem`; kiểm tra cloud-init, Docker, Caddy, firewall và fingerprint SSH.
2. Tạo DNS A `staging-focusflow.coftech.dev` trỏ IP thực của VM; kiểm tra HTTPS.
3. Chuẩn bị SMTP gửi OTP, endpoint AI có HTTPS truy cập được từ VM, secrets GitHub staging và image qua CI.
4. Deploy, kiểm tra health và các luồng chính; diễn tập backup/restore, rollback, giám sát. Chưa xác minh những bước này.

## Cập nhật 06/12/2026 — VM và DNS

- Azure báo triển khai tài nguyên thành công; `focusflow-staging` đang Running, IP `65.52.181.197`, loại `Standard_B2als_v2`.
- Cloudflare đã lưu A `staging-focusflow.coftech.dev` → `65.52.181.197`, DNS only. Bản ghi được đọc lại trong dashboard.
- Cloud-init kết thúc trạng thái error do thiếu `/run/sshd` lúc chạy `sshd -t`; đã tạo thư mục và hoàn tất các lệnh dịch vụ còn lại bằng Azure Run Command. SSH, Docker, Caddy, fail2ban báo active. Lịch sử cloud-init vẫn ghi error; không khẳng định cloud-init hoàn toàn thành công.
- Đã bổ sung tạo `/run/sshd` trong `deploy/azure/cloud-init.yaml` cho lần tạo máy sau.
- `caddy validate` với biến domain thành công. Curl từ VM tới hostname HTTPS trả HTTP/2 502; TLS được kết nối và 502 phù hợp việc ứng dụng chưa chạy, chưa chứng minh truy cập từ máy bên ngoài.
- Khóa SSH được tìm thấy trong Downloads; chưa kiểm tra đăng nhập SSH vì môi trường shell không kết nối được đến VM. Không lưu nội dung khóa vào báo cáo.
- `main` local có 329 mục thay đổi; workflow deploy và thư mục deploy chưa được commit. Lần chạy GitHub Actions gần nhất được kiểm tra có frontend thành công, backend và e2e thất bại. Chưa có bằng chứng ứng dụng được triển khai hoặc health check thành công.
- VM vẫn chạy và có thể tiêu hao credit. SSH 22 đang mở Internet; cần giới hạn phù hợp và bảo vệ khóa.

## Kiểm tra và khắc phục tiếp — 06/12/2026

Đã tái hiện lỗi CI của pedagogy linter trên working tree: 19 test pass, test performance fail với median 2,231 ms so với ngưỡng 2 ms. Nguyên nhân là Unicode normalization và regex tìm số/nhãn chuỗi được chạy lại cho mỗi cặp tiêu đề. Đã tính signature mỗi tiêu đề một lần trong phạm vi một lần lint, không dùng global cache, không đổi tiêu chí duplicate hoặc nới ngưỡng test.

Sau sửa: toàn bộ `tests/unit/planning/test_pedagogy_linter.py` đạt **20 passed**, gồm performance; ruff check, ruff format và mypy strict của file sửa đều đạt. Bộ fixture kiểm deploy/rollback/renderer đạt **10 tests OK** (không kết nối VM).

Chạy rộng unit backend: **901 passed, 3 failed, 1 deselected**, dừng tại maxfail=3. Ba lỗi gặp khi import LiteLLM/khởi tạo Google GenAI vì HTTPX nhận SOCKS proxy của môi trường nhưng thiếu package socksio. Đây chưa phải toàn bộ suite xanh; môi trường local đang Python 3.14, dự án quy định Python 3.12. Không xóa proxy hoặc tắt kiểm tra để vượt qua giới hạn mạng.

Chặn thực tế còn lại:
- `ssh-keyscan 65.52.181.197` trả **Operation not permitted** từ môi trường thực thi, không phải bằng chứng VM sai SSH.
- Docker daemon của Mac trả **permission denied**; chưa chạy được integration/E2E bằng container.
- GitHub Environment staging chưa có secret nào, chỉ có biến FOCUSFLOW_DOMAIN; SMTP, AI endpoint và các secrets staging chưa hoàn tất.
- Workflow deploy và tooling còn chưa commit/publish. Kho .git trong môi trường này chỉ có quyền đọc; không thể hoàn tất commit/push qua shell được cấp quyền hiện tại.

Ứng dụng vẫn chưa được nghiệm thu deploy; không coi TLS 502 hoặc các fixture unit test là hệ thống đã chạy. Các thay đổi sửa lỗi đang nằm trong working tree để tiếp tục kiểm tra và đưa lên GitHub bằng môi trường có quyền cần thiết.
