# CofTech — Cloudflare DNS và Azure staging

Ngày ghi nhận: 05/12/2026 (Asia/Saigon). Kiểm tra trực tiếp Chrome đăng nhập của người dùng. Đây là trạng thái thực tế, không phải xác nhận FocusFlow đã deploy.

## Đã hoàn tất

- Đăng nhập Name.com qua Google sau khi người dùng duyệt rõ quyền sử dụng luồng SSO.
- Đổi toàn bộ nameserver của `coftech.dev` sang `jihoon.ns.cloudflare.com` và `ursula.ns.cloudflare.com`. Name.com xác nhận **Nameservers saved** và hiển thị DNS đang được quản lý bên ngoài.
- Cloudflare xác nhận **Your domain is now protected by Cloudflare**.
- Đổi SSL/TLS từ Full sang **Full (strict)**; đã đọc lại giá trị hiện hành sau lưu.
- Bật **Always Use HTTPS**; giao diện xác nhận checked.
- Kiểm tra trước khi đổi: registry chưa có DS. Sau chuyển delegation, Name.com đọc được DNSKEY của Cloudflare.

## DNSSEC — chờ duyệt cuối

Cloudflare đã bật ký DNS và cung cấp DS; chưa gửi DS lên registry. Bộ duyệt tự động chặn gửi DS tại Name.com vì cần quyền riêng cho thao tác có thể làm lỗi phân giải khi nhập sai. Đã gửi câu hỏi duyệt cho người dùng.

Bản đã đối chiếu: Key Tag 2371, Algorithm 13, Digest Type 2 (SHA-256). Chỉ gửi giá trị DS hiện hành lấy từ Cloudflare; không đoán, không tạo lại signing key, không xóa DS khác.

## Azure — bản nháp đã qua validation, chưa tạo VM

- Subscription Azure for Students đang Active; quyền Owner; còn 100/100 USD credit, chi phí tháng hiện tại 0 USD tại thời điểm kiểm tra.
- Policy `Allowed resource deployment regions` cho phép đúng: japaneast, japanwest, eastasia, koreacentral, malaysiawest.
- Bản nháp Singapore bị RequestDisallowedByAzure. Đã đọc policy thực tế và chuyển sang **East Asia**, không tìm cách bỏ policy.
- Bản nháp East Asia đã hết lỗi validation và nút Create được bật. Chưa bấm Create.

| Thuộc tính | Đã chuẩn bị trong portal |
|---|---|
| Resource group | rg-focusflow-staging |
| VM | focusflow-staging |
| Region | East Asia |
| Image | Ubuntu Server 24.04 LTS, x64 Gen2 |
| Size | Standard_B2als_v2, 2 vCPU / 4 GiB |
| Availability | Không yêu cầu redundancy/zone |
| OS disk | 64 GiB StandardSSD_LRS |
| Authentication | SSH Ed25519; user deploy; key mới dự kiến focusflow-staging-key |
| Network | Public IPv4 mới; HTTP 80, HTTPS 443, SSH 22 |
| Tag | focusflow=staging |
| Hostname dự kiến | staging-focusflow.coftech.dev |
| Bootstrap | cloud-init từ deploy/azure/cloud-init.yaml, thay hostname ở Caddy |

Cloud-init chuẩn bị Docker/Compose, Caddy, UFW, fail2ban, swap 2 GB, SSH không password/root, cập nhật hệ thống và cron backup. Chưa thể xác nhận cài thành công trước khi tạo VM và kiểm cloud-init.

## Chi phí và quyền đang chờ

Portal tại East Asia báo compute **0.0526 USD/giờ**, khoảng **38.40 USD/tháng**. Giá này không bao gồm SSD, public IP, diagnostics, backup và lưu lượng. Đã hỏi duyệt ngân sách tối đa 50 USD credit cho 30 ngày; chưa coi ngân sách dự kiến là hard cap của Azure. Không nâng subscription sang Pay-As-You-Go, không chấp thuận khoản chi ngoài credit.

Tạo VM còn liên quan điều khoản Marketplace, public SSH và khóa quản trị mới. Chưa tạo khóa, chưa tải private key, chưa đặt private key vào repo.

## Phần tiếp theo

1. Sau khi được duyệt: gửi đúng DS ở Name.com, kiểm DS được registry chấp nhận và Cloudflare DNSSEC Active.
2. Sau khi được duyệt tạo VM: hoàn tất Create và giữ private key an toàn; kiểm public IP, cloud-init, Docker/Caddy/firewall/sshd và host fingerprint qua Azure Console.
3. Tạo A cho staging-focusflow trỏ IP thật, ban đầu DNS only để origin tự lấy certificate; xác minh HTTPS rồi chuyển proxied với Full (strict). Không trỏ đến IP giả hoặc IP trang parking.
4. Chuẩn bị GitHub staging environment, secrets riêng, image đã qua gates; deploy, migrate, smoke, backup/restore và rollback thật. Secret scan/CI và quyền ghi Git vẫn cần xử lý như báo cáo rubric trước.
5. Chưa thay các A wildcard/apex/www nhập từ trang parking `91.195.240.94`; chúng không phải IP máy chủ FocusFlow. Chưa có A staging do chưa có VM/IP.

Tra NS/DS qua dig trong môi trường shell bị timeout (không có DNS server reachable); không dùng kết quả đó để khẳng định DNS chưa chuyển. Các kết quả nameserver, Active và DNSKEY ở trên là quan sát trực tiếp giao diện Name.com/Cloudflare.

## GitHub staging đã chuẩn bị

Đã tạo Environment `staging` trên Coffat/FocusFlow, bật custom deployment branch policies và chỉ cho branch `main`. Đã đặt biến không bí mật `FOCUSFLOW_DOMAIN=staging-focusflow.coftech.dev`. Các giá trị đã đọc lại qua API; không tạo private key, không đặt secret giả, không chạy workflow deploy khi chưa có VM và đầy đủ secrets.

Giới hạn branch này không thay thế việc review PR hoặc required reviewer. Chưa cấu hình required reviewer thay người dùng, chưa merge/push code.
