# Vận hành staging Azure

Trạng thái: **đã triển khai và nghiệm thu đợt 1** trên Azure VM `65.52.181.197` (`focusflow.coftech.dev`, ngày `2026-12-13`, SHA `6be66004fce3`). Còn chờ bật lại Cloudflare Proxied, kiểm thử UI đăng ký OTP / Google Calendar trên trình duyệt và cài UptimeRobot (H6). Ghi thêm nhật ký khi người thứ hai diễn tập độc lập.

## Topology và chuẩn bị

Caddy chạy trên VM (region mặc định `eastasia`, VM size `Standard_B2als_v2`, domain mặc định `staging-focusflow.coftech.dev`), nhận 80/443, cấu hình `servers { trusted_proxies static ... }` gồm loopback, RFC1918 và các dải IPv4/IPv6 chính thức của Cloudflare để giữ nguyên IP thật của client trong `X-Forwarded-For` khi bật Cloudflare Proxied, rồi proxy tới nginx/frontend tại 127.0.0.1:8080. Backend cũng nhận `RATE_LIMIT_TRUSTED_PROXIES` gồm cùng danh sách dải IP tin cậy này qua `docker-compose.prod.yml` và `render_env.py`. Nginx proxy /api tới backend:8000 và tắt buffering SSE. Compose có 4 service thường trực: postgres (pgvector/pg16), redis (Redis 7/AOF), backend (Uvicorn, Taskiq worker và một scheduler qua Supervisord), frontend. migrate là service một lần trong profile migrate. Không có service worker/scheduler riêng trong compose hiện tại; ADR-006 gốc còn mô tả cũ, xem [đề xuất addendum](../decisions/proposals/ADR-006-addendum-azure-vm-staging.md).

H1/H2: rotate Google secret đã lộ, xử lý quyền repo và lịch sử theo quyết định nhóm. Không rewrite lịch sử để làm scanner xanh khi chưa duyệt. H3: chạy [hướng dẫn Azure](../../deploy/azure/README.md), kiểm cloud-init và host key. H4: tạo GitHub Environment staging; chỉ cho main deploy và nên yêu cầu reviewer.

Secrets: STAGING_SSH_HOST, STAGING_SSH_USER, STAGING_SSH_KEY, STAGING_SSH_KNOWN_HOSTS, POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB, REDIS_PASSWORD, SECRET_KEY, FERNET_KEY, CALENDAR_ENCRYPTION_KEY, WEBCAL_SALT, GOOGLE_CLIENT_ID (có thể đặt ở Secrets hoặc Vars), GOOGLE_CLIENT_SECRET, LLM_API_KEY, EMAIL_USER, EMAIL_PASS, EMBEDDING_API_KEY; tùy chọn PAYMENT_WEBHOOK_SECRET, PAYOS_*, MOMO_*, VNPAY_* nếu bật thanh toán; GHCR_READ_TOKEN nếu package không cho GITHUB_TOKEN pull. Vars: FOCUSFLOW_DOMAIN (ví dụ `staging-focusflow.coftech.dev`), LLM_BASE_URL, EMAIL_HOST, EMAIL_PORT (587), EMAIL_FROM; tùy chọn EMBEDDING_PROVIDER (`google_ai_studio`, `local`, hoặc `embeddinggemma`), EMBEDDING_BASE_URL, EMBEDDING_MODEL, EMBEDDING_DIMENSIONS, BILLING_RELEASE_MODE (`FREE_BETA` mặc định hoặc `PAID_ENABLED`), BILLING_ENABLED_METHODS, APP_PUBLIC_API_URL. Password DB/Redis cần URL-safe, vì compose dựng URI từ các phần này; dùng giá trị mới riêng cho staging. Không chép secret từ dev hoặc commit lịch sử.

H5: CobHub cần HTTPS URL truy cập được từ VM và API key. Giữ Hydrogen low/medium/high; không fallback sang Gemini 3.8. WP6 đã được nối trong working tree nhưng chưa nghiệm thu trên PostgreSQL/worker thật. Compose/renderer cho phép bootstrap key rỗng, AI_CONFIG_SOURCE=auto. Nhập key qua admin trước khi gọi gateway cần xác thực; không coi bootstrap thiếu key là LLM đã hoạt động. SMTP cần hoạt động cho đăng ký OTP. Staging cấu hình `CALENDAR_PROVIDER=google` (với `GOOGLE_REDIRECT_URI=https://<domain>/api/v1/account/calendar/google/callback` và `CALENDAR_WEBHOOK_BASE_URL=https://<domain>`) và `PAYMENT_PROVIDER=multi` (`BILLING_RELEASE_MODE=FREE_BETA` chặn giao dịch thật ở chế độ mặc định).

## Deploy và xác minh

PR phải được người khác review. Merge vào main → quality chạy lint/test/security/build/scan → publish image đã scan lên GHCR. Tag `sha-<12 ký tự đầu SHA>`, cùng tag ở backend/frontend. deploy-staging chỉ nhận quality push main thành công từ đúng repo; không dùng workflow_run của fork PR. Job dùng SSH host key pin, secrets đi qua stdin JSON, remote renderer tạo .env và .deployment.json quyền 600. Không source .env như shell.

Trên VM, deploy.sh pull image, đợi PostgreSQL/Redis healthy, chạy migrate, thay backend/frontend không build rồi kiểm health tối đa 30 lần. Thành công mới ghi .current_tag. Thất bại health thì trở về image cũ, job vẫn đỏ. Migration lỗi dừng trước khi thay app.

```bash
# Chạy trên VM sau khi tooling/.env đã được CD chuẩn bị; không nhập secret vào command line.
cd /opt/focusflow
bash deploy/scripts/deploy.sh sha-0123456789ab
curl --fail https://<domain>/api/health
docker compose --env-file .env -f docker-compose.prod.yml ps
cat .current_tag
```

Tag ví dụ không phải image đã publish. Có thể dùng workflow_dispatch mode deploy + image_tag từ quality main thành công. Job summary ghi commit UTC và runner smoke UTC; chỉ kết luận ≤15 phút từ dữ liệu thật, không tính thời gian viết YAML là deploy.

## Rollback

```bash
cd /opt/focusflow
bash deploy/scripts/rollback.sh
cat .current_tag
curl --fail https://<domain>/api/health
```

Hoặc workflow_dispatch mode rollback. **Không tự downgrade schema**. Migration phải tương thích image cũ; nếu không, dừng và khôi phục có kiểm soát với người phụ trách dữ liệu. Rollback image không rollback .env/secret và cũng không khôi phục dữ liệu. Chưa có minh chứng rollback trên VM thật.

## Backup và restore

```bash
cd /opt/focusflow
bash deploy/scripts/backup.sh
```

Backup custom format có checksum, lưu backups/postgres quyền owner-only; giữ 7 ngày. Cần bản sao ngoài VM được bảo vệ và thử restore định kỳ; backup trên cùng disk không bảo vệ khi mất VM/disk. Chưa có restore thật được nghiệm thu trong đợt này.

Cloud-init mới tạo `/etc/cron.d/focusflow-backup` chạy dưới user deploy. VM dùng UTC: cron `0 19 * * *` tương đương 02:00 ICT ngày kế tiếp. Kiểm `timedatectl` và file cron sau provision. Không thêm crontab trùng. Với VM cũ chưa có cron này, người phụ trách có thể thêm dòng tương đương sau vào `crontab -e` của deploy:

```cron
0 19 * * * cd /opt/focusflow && bash deploy/scripts/backup.sh >> /opt/focusflow/backup.log 2>&1
```

Thử restore vào **DB tạm có tên mới**, không dùng tên DB đang phục vụ. Lấy đúng dump và kiểm checksum. Với user/DB khác template, truyền --user đúng user đã cấu hình.

```bash
bash scripts/restore_postgres.sh --container focusflow-postgres-prod \
  --user focusflow_user --file backups/postgres/<dump>.dump --database focusflow_restore_check
```

Script từ chối ghi vào DB có sẵn nếu thiếu --confirm-target. Không tự chạy --clean vào staging. Direct mode dùng DATABASE_URL qua libpq env (kể cả URL asyncpg), target --database vẫn là DB phục hồi, không phải DB trong URI. Credentials không in ra log/argv. Khi thử xong, việc xóa DB tạm cần người phụ trách duyệt riêng.

## Logs, monitoring và sự cố

```bash
docker compose --env-file .env -f docker-compose.prod.yml logs --tail=100 backend frontend
sudo journalctl -u caddy --since '15 minutes ago' --no-pager
sudo tail -n 100 /var/log/caddy/focusflow.log
docker top focusflow-backend-prod
```

Supervisorctl không có socket trong config hiện tại, nên dùng danh sách process và logs để kiểm Uvicorn/worker/scheduler. Không đưa raw logs vào báo cáo nếu còn PII/secret.

| Triệu chứng | Kiểm tra và xử lý |
|---|---|
| Caddy 502 | Backend/frontend healthy chưa; port 127.0.0.1:8080; compose logs; chưa cần đổi DNS |
| TLS chưa cấp | DNS/IP đúng, NSG/UFW mở 80/443, cloud-init hoàn tất, Caddy log |
| Migration lỗi | Giữ app cũ; xem lỗi và schema version; không tự downgrade hoặc bỏ migration |
| LLM lỗi | CobHub HTTPS reachable từ VM, đúng Hydrogen model, key đúng; 127.0.0.1 máy cá nhân không dùng được từ VM |
| Đăng ký không nhận OTP | SMTP host/port/credential và quota nhà cung cấp; không bypass OTP trong production |
| Image pull bị từ chối | Quyền đọc package GHCR, namespace chữ thường, tag đã publish |
| Scanner đỏ | Đọc artifact; rotate secret/upgrade dependency hoặc đề xuất ngoại lệ có hạn; không tắt gate |

H6: UptimeRobot monitor https://<domain>/api/health, email người phụ trách. Khi đã duyệt thời gian thử gián đoạn, tắt frontend trong 2 phút rồi bật lại; lưu cảnh báo thật và run ID. Chưa tự thực hiện gián đoạn trong đợt chuẩn bị này. Health không thay thế kiểm smoke các luồng học tập hoặc đo khả năng LLM.

Xoay secret qua Environment staging → deploy lại có kiểm soát; đổi FERNET_KEY phải có kế hoạch re-encrypt dữ liệu cũ trước, không đổi tùy tiện. Thu hồi SSH key/host key phải cập nhật known_hosts qua nguồn tin cậy. Không đặt StrictHostKeyChecking=no.

## Tắt VM khi không dùng

```bash
az vm deallocate -g rg-focusflow-staging -n focusflow-staging
az vm start -g rg-focusflow-staging -n focusflow-staging
```

Deallocate vẫn có thể tính phí disk/public IP. Không xóa volumes. Theo dõi credit bằng Azure Portal.

## Nhật ký diễn tập

| Ngày (UTC) | Người thực hiện | Domain | SHA / Tag | Run ID (Quality / Deploy) | Kết quả |
|---|---|---|---|---|---|
| 2026-12-13 | Agent + Owner | `focusflow.coftech.dev` | `6be66004fce3` (`sha-6be66004fce3`) | `49086272395` / `49086786423` | **Deploy CD**: pass (`1m39s`, 4 container healthy, `/api/health` + `/api/v1/auth/config` + `/` trả HTTP 200, TLS Let's Encrypt hợp lệ). **AI/Embedding**: CobHub `gemini-4-hydrogen-low` HTTP 200 và local `google/embeddinggemma-300m` (`768` dims) qua Cloudflare Tunnel đạt từ container backend. **Backup/Restore**: dump `161637 B`, SHA-256 verified, restore vào `focusflow_restore_check` RTO `1424 ms` (`38` bảng public, `26` triggers, Alembic `0023_remove_mock_constraints`). **Rollback drill**: `deploy.sh sha-51aecf250579` → `rollback.sh` về `sha-6be66004fce3` thành công, `/api/health` healthy. Lưu ý còn cần: bật Cloudflare Proxied + `Full (strict)` + WAF IP allowlist cho 2 tunnel, test UI OTP/Google Calendar thật, setup UptimeRobot và duyệt `DROP DATABASE focusflow_restore_check`. |

Chờ thành viên thứ hai diễn tập độc lập (dựng lại / verify từ đầu) để bổ sung bản ghi tiếp theo.
