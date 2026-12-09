# Azure staging — WP4

Trạng thái: script đã chuẩn bị, **chưa provision hoặc xác minh trên Azure**. H3 do người phụ trách thực hiện; không chạy script chỉ để kiểm syntax vì script tạo tài nguyên tính phí.

Chuẩn bị Azure CLI, đăng nhập đúng subscription Azure for Students và SSH public key (không đưa private key vào repo). Tra giá hiện hành tại [Azure Pricing Calculator](https://azure.microsoft.com/pricing/calculator/) cho Linux Standard_B2als_v2, East Asia, disk 64 GB, Standard Public IPv4, lưu trữ backup và băng thông. Chưa có báo giá được xác minh; credit sinh viên không có nghĩa mọi tài nguyên miễn phí.

```bash
az login
az account set --subscription '<subscription-id>'
export AZURE_SUBSCRIPTION_ID='<subscription-id>'
export SSH_PUBLIC_KEY_FILE="$HOME/.ssh/focusflow-staging.pub"
export DNS_LABEL='<nhan-dns-duy-nhat>'
# Có thể đặt SSH_SOURCE='<IP-cua-ban>/32' khi chỉ deploy thủ công.
bash deploy/azure/provision.sh
```

Các biến tùy chọn: RESOURCE_GROUP, LOCATION, VM_NAME, VM_SIZE, OS_DISK_GB (32–64), SSH_SOURCE, FOCUSFLOW_DOMAIN. Mặc định: rg-focusflow-staging, eastasia, focusflow-staging, Standard_B2als_v2, 64, `*`, staging-focusflow.coftech.dev. Chạy lại không tạo VM thứ hai, không chạy lại cloud-init trên VM đã có. Script từ chối VM cùng tên không có tag hoặc vẫn cho đăng nhập mật khẩu. Không coi idempotence là cơ chế sửa mọi drift; kiểm cấu hình nếu lần chạy đầu bị gián đoạn.

Mặc định NSG mở 22 toàn Internet để GitHub-hosted runner SSH được; password/root login bị tắt, chỉ dùng key và fail2ban. Đây là trade-off của staging, không phải yêu cầu mở PostgreSQL/Redis ra ngoài. Thành viên nhóm docker có quyền tương đương root; bảo vệ SSH deploy key như secret quản trị. Khi có runner cố định, thu hẹp SSH_SOURCE.

Sau khi có domain/IP từ script, kiểm host key qua Azure Console trước khi thêm vào known_hosts. Không tắt StrictHostKeyChecking.

```bash
ssh deploy@<domain> 'sudo cloud-init status --wait'
ssh deploy@<domain> 'sudo systemctl status caddy docker fail2ban --no-pager'
curl -I https://<domain>
```

Chưa deploy app thì Caddy có thể trả 502 sau khi lấy certificate. Kiểm Caddy log để phân biệt app chưa chạy và TLS chưa cấp. Tên cloudapp/DNS thực tế lấy từ Azure, không suy đoán hậu tố. Xác minh CobHub có URL dùng được từ VM trước khi cấu hình CD; 127.0.0.1 trên VM không phải máy cá nhân.

```bash
az vm deallocate -g rg-focusflow-staging -n focusflow-staging
az vm start -g rg-focusflow-staging -n focusflow-staging
```

Deallocate dừng phí compute, disk và public IP có thể tiếp tục tính phí. Không chạy xóa resource group hoặc database trong quy trình này.

Nguồn triển khai: [Azure CLI VM quickstart](https://learn.microsoft.com/en-us/azure/virtual-machines/linux/quick-create-cli), [cloud-init trên Azure](https://learn.microsoft.com/en-us/azure/virtual-machines/linux/using-cloud-init), [Docker Engine Ubuntu](https://docs.docker.com/engine/install/ubuntu/), [Caddy Debian/Ubuntu](https://caddyserver.com/docs/install#debian-ubuntu-raspbian).
