# Plan thực thi 3 ngày cho Codex — nâng điểm Rubric CNPM v2 (FocusFlow)

> Ngày lập: 04/12/2026 · Người giao việc: nhóm FocusFlow · Người thực thi: Codex (agent) + 2 thành viên
> Rubric: `docs/Rubric_Do_An_Mon_Hoc_CNPM_v2.docx.md` · Audit gốc: `docs/audits/rubric-v2-consistency/00..07`

## 0. Mục tiêu và nguyên tắc

**Mục tiêu:** trong 3 ngày, đóng các khoảng trống *minh chứng* đang kéo điểm (không thêm tính năng nghiệp vụ):

| Tiêu chí | Hiện trạng đã kiểm (04/12) | Đích sau 3 ngày |
|---|---|---|
| TC2.6 CI/CD (G6) | 8/8 run gần nhất trên `main` ĐỎ; 3 job (backend, frontend, e2e); không CD, không security scan | Pipeline ≥ 6 chặng xanh; CD tự động lên staging Azure; health check + alert; rollback |
| TC2.2 Hoàn thiện | Chỉ chạy local (trần Mức 3) | Staging HTTPS công khai, người dùng thật truy cập |
| TC2.7 Người dùng (G7) | 0 người dùng thật | Bộ công cụ thực nghiệm sẵn sàng; dữ liệu do người thật nhập (Codex KHÔNG tạo dữ liệu) |
| TC2.4 Mã nguồn | 0 lỗi lint/mypy; chưa có báo cáo gitleaks/duplication; PR review 14/28 | Báo cáo gitleaks sạch, báo cáo duplication, mọi PR mới có review |
| TC2.3 AI | `docs/ai-usage-log.md` 29 dòng | ≥ 5 lỗi AI có phân tích nguyên nhân + commit hash thật |
| TC2.1 Thiết kế | Thiếu deployment/sequence khớp code | Deployment diagram + runbook + addendum ADR-006 |
| Tính năng bổ sung (yêu cầu nhóm 04/12) | Provider/key/model LLM chỉ đặt qua `.env`; staging dùng CobHub | Admin cấu hình provider, base URL, API key, model trên giao diện (WP6) — vẫn dùng CobHub làm mặc định |

> **Lưu ý cố định về model LLM (người dùng chốt 04/12/2026):** hệ thống **tiếp tục dùng `gemini-4-hydrogen` qua gateway CobHub** (`LLM_MODEL_LOW/MEDIUM/HIGH = gemini-4-hydrogen-low/-medium/-high`) cho đến khi **chính người dùng** đăng nhập Admin Portal đổi cấu hình, hoặc yêu cầu đổi model bằng lời trong chat/PR. Codex **không** được: đổi giá trị model/provider mặc định trong `.env.example`, `config.py`, `deploy/staging.env.example`, compose, seed hay migration; tạo sẵn bản ghi `is_active` trong `ai_provider_configs` (bảng khởi tạo **rỗng** → resolver rơi về env = Hydrogen qua CobHub); hay tự chuyển sang model rẻ hơn để tiết kiệm chi phí. Gemini 3.8 Flash không còn được hỗ trợ trên CobHub — không dùng làm mặc định hay fallback.

**Luật bắt buộc cho Codex (đọc trước khi làm):**

1. Đọc `AGENTS.md`, nạp skill `focusflow-backend` / `focusflow-frontend` theo phạm vi. Mọi luật mục 4 của AGENTS.md vẫn áp dụng.
2. **Không** thêm bảng, migration, tính năng nghiệp vụ, thư viện runtime lớn — **ngoại lệ duy nhất là WP6** (1 bảng + 1 migration + tính năng admin cấu hình LLM), — **người dùng đã duyệt thêm bảng `ai_provider_configs` ngày 04/12/2026** (36 → 37 bảng, `shared_kernel` 4 → 5); ghi câu này vào mô tả PR WP6. Công cụ CI (gitleaks, pip-audit, trivy) và Caddy (chạy trên VM, ngoài repo runtime) được phép.
3. **Không** chạm file `.env` thật, **không** in/commit secret, **không** `git push --force`, **không** xóa dữ liệu, **không** sửa nội dung ADR/SRS (chỉ thêm file addendum/proposal).
4. **Không** tắt hoặc nới cổng chất lượng để cho qua (không `skip`, không hạ `--cov-fail-under`, không xóa test). Test thật sự sai thì sửa test và ghi lý do vào `docs/testing/defect-log.md`.
5. **Không bao giờ tạo dữ liệu người dùng, phiếu khảo sát, điểm SUS, biên bản hay commit hash giả.** Vi phạm = V4 (toàn đồ án 0 điểm). Mọi số liệu trong tài liệu phải truy được tới file/log/commit thật.
6. Mỗi Work Package (WP) làm trên **một nhánh riêng** `ops/wpXX-<slug>`, Conventional Commits, mở PR vào `main`, chờ thành viên còn lại review (TC2.4 cần ≥ 60–90% PR có review). Codex không tự merge.
7. Sau mỗi WP chạy cổng chất lượng liên quan và dán kết quả vào mô tả PR:
   - Backend: `cd backend && ruff check . && ruff format --check . && mypy --strict src && lint-imports && pytest -q`
   - Frontend: `cd frontend && npx ng lint && pnpm exec ng test --watch=false && npx ng build --configuration production`
   - Toàn bộ: `bash scripts/quality-gates.sh all`
8. Ghi một dòng vào `docs/ai-usage-log.md` cho mỗi WP: công cụ, phạm vi, prompt chính, phần AI sinh, phần người sửa, lỗi AI phát hiện (nếu có), commit hash (điền sau khi commit).

## 1. Việc chỉ con người làm được (Codex không làm, chỉ nhắc)

| Mã | Việc | Hạn | Ghi chú |
|---|---|---|---|
| H1 | **Rotate Google OAuth Client Secret** trên Google Cloud Console; chụp ảnh thời điểm thu hồi lưu `docs/evidence/security/` (che giá trị) | Ngày 1 sáng | Commit `a5e5282` chứa secret đầy đủ vẫn truy cập được trên GitHub qua SHA dù `main` đã sạch; bản local nằm trong `refs/stash` |
| H2 | Tạm đặt repo **private**, mời hội đồng làm collaborator; cân nhắc liên hệ GitHub Support xin purge commit cache | Ngày 1 | Sau khi rotate, secret cũ vô hiệu nên rủi ro còn lại là uy tín |
| H3 | Kích hoạt **Azure for Students**, cài `az` CLI, chạy script WP4 (tạo VM tốn credit — người duyệt) | Ngày 1 | VM ~4 GB RAM (vd. `Standard_B2s`), region Southeast Asia; tra giá trên Azure Pricing Calculator |
| H4 | Tạo GitHub Environment `staging` và nhập secrets theo bảng ở WP5 | Ngày 1 tối | Sinh `SECRET_KEY`, `FERNET_KEY`, `CALENDAR_ENCRYPTION_KEY`, `WEBCAL_SALT`, mật khẩu DB/Redis **mới** |
| H5 | Giữ `gemini-4-hydrogen` qua CobHub làm model đang chạy. Xác nhận **CobHub có base URL truy cập được từ Internet** (VM Azure không gọi được `127.0.0.1:8045` trên máy cá nhân) và có API key CobHub dùng cho staging. Sau khi deploy, admin nhập provider/URL/key/model qua màn hình WP6 | Ngày 1 | Nếu CobHub chỉ chạy local: cần chạy CobHub trên chính VM hoặc một host công khai — báo Codex trước WP5 |
| H5b | ~~Duyệt thêm bảng `ai_provider_configs`~~ **Đã duyệt 04/12/2026**. **Đã chốt: cho lưu model chưa có giá và đánh dấu UNPRICED** (phản hồi người dùng 04/12/2026) | Trước khi Codex làm WP6 mục 7 | Liên quan chi phí — AGENTS.md yêu cầu người dùng quyết |
| H6 | Đăng ký **UptimeRobot** (free) monitor `https://<DOMAIN>/api/health`, cảnh báo email; chụp màn hình | Ngày 2 | Minh chứng "Monitoring và cảnh báo" TC2.6 Mức 5 |
| H7 | Tung Google Form khảo sát nhu cầu (≥ 30 phiếu thật) + tuyển 10–12 người dùng **đúng nhóm mục tiêu**, không chỉ bạn cùng lớp | Ngày 1 → 2 | TC1, TC2.7 |
| H8 | Điều phối 2 vòng thực nghiệm người dùng (WP8), sửa theo phản hồi giữa 2 vòng | Ngày 2–3 | |
| H9 | Review và merge PR của Codex; xin chữ ký GVHD cho bản cam kết và sổ tiến độ (G1/G2) | Liên tục | |

## 2. Work Packages cho Codex

### WP1 — Đưa CI về xanh (Ngày 1, ưu tiên cao nhất)

Nhánh: `ops/wp01-ci-green` · Rubric: TC2.5, TC2.6, G6, G8

Nguyên nhân đỏ đã xác định từ run `47107755539`:

1. **Test hiệu năng flaky** `backend/tests/unit/planning/test_pedagogy_linter.py::test_pedagogy_linter_performance_under_two_milliseconds` — đo trung bình 50 lần *dưới instrumentation coverage* (CI ra 3,594 ms > 2 ms).
   - Sửa: đo **median** của ≥ 200 lần sau warm-up; thêm marker `perf` (đăng ký trong `pyproject.toml`); chạy test `perf` ở bước riêng **không bật coverage** (`pytest -m perf -p no:cov`), bước coverage chạy `-m "not perf"`. Giữ ngưỡng 2 ms cho môi trường không coverage. Không xóa, không skip.
   - Cập nhật `scripts/quality-gates.sh` (`backend-tests`) cho đúng 2 bước trên; không đổi `--cov-fail-under=95`.
2. **E2E không build được image**: log `Unable to find lockfile at uv.lock, but --frozen was provided`.
   - Sửa `backend/Dockerfile`: `COPY pyproject.toml uv.lock README.md ./` và **bỏ** nhánh fallback `|| uv sync --no-install-project --no-dev` (fallback che lỗi, build không tái lập). Thêm `COPY supervisord.prod.conf` nếu image prod cần (hiện được mount qua volume trong `docker-compose.prod.yml`; giữ cách nào thì ghi rõ).
3. **E2E đỏ** (cần tái hiện local bằng `docker compose up -d --build` rồi `pnpm exec playwright test <spec>`):
   - `e2e/p2a-data-consistency.spec.ts` Workflow 7 (HTTP 500 → rollback) và Workflow 9 (rapid navigation).
   - `e2e/roadmap-dashboard-sync.spec.ts` Workflow 4 (Apply fails 500).
   - Một spec availability "Quick Drawer isolation" (`toBeVisible` không thấy phần tử) và lỗi `POST /proposals/manual failed: Internal Server Error`.
   - Quy trình: viết lại bước tái hiện → xác định lỗi nằm ở code hay ở test → sửa đúng chỗ → thêm regression test tầng thấp nhất có thể (unit/integration) nếu là lỗi code → ghi `docs/testing/defect-log.md` (ID, mô tả, nguyên nhân gốc, commit sửa).
   - Nếu một ca không sửa được trong 3 giờ: **dừng, báo người dùng**, không tự đánh dấu skip.

**Hoàn thành khi:** 3 job `backend`, `frontend`, `e2e` xanh trên PR và trên `main` sau merge; link run dán vào PR.

### WP2 — Chặng bảo mật và phân tích tĩnh trong CI (Ngày 1)

Nhánh: `ops/wp02-security-gates` · Rubric: TC2.4, TC2.6

Thêm vào `.github/workflows/quality.yml` (hoặc file `security.yml` riêng, chạy trên `pull_request` và `push` `main`):

1. **Secret scan** bằng gitleaks CLI qua Docker image (tránh vấn đề license của action cho org): quét toàn lịch sử (`fetch-depth: 0`). Thêm `.gitleaks.toml` chỉ allowlist các chuỗi **đã che** trong tài liệu audit (ví dụ mẫu `GOCSPX...gGei`), không allowlist cả thư mục. Xuất SARIF/JSON làm artifact.
2. **Dependency scan**: backend `uv export --frozen --no-dev > req.txt && uvx pip-audit -r req.txt`; frontend `pnpm audit --prod --audit-level=high`. Lỗ hổng high/critical làm fail; lỗ hổng không có bản vá thì ghi ngoại lệ có hạn vào `docs/engineering/tech-debt-register.md`.
3. **Image scan** (sau WP3): `aquasecurity/trivy-action` quét image backend/frontend, `severity: CRITICAL,HIGH`, `ignore-unfixed: true`.
4. **Duplication report**: chạy `npx jscpd` cho `frontend/src` và `backend/src` (ngưỡng tham chiếu ≤ 3%), lưu artifact; chỉ báo cáo, không làm fail ở vòng này.
5. Lưu bản báo cáo lần chạy sạch đầu tiên vào `docs/evidence/security/` (gitleaks, pip-audit, pnpm audit, jscpd) — file sinh từ CI, không viết tay.

**Hoàn thành khi:** các chặng mới xanh trên `main`; artifact tải được; `docs/evidence/security/README.md` liệt kê run ID và ngày.

### WP3 — Đóng gói image và đẩy GHCR (Ngày 1–2)

Nhánh: `ops/wp03-image-publish` · Rubric: TC2.6 (chặng đóng gói)

1. Workflow job `publish-images` chỉ chạy khi `push` vào `main` và các job trước xanh: build `backend/Dockerfile` và `frontend/Dockerfile.prod` bằng `docker/build-push-action` (cache `type=gha`), đẩy lên `ghcr.io/<owner>/focusflow-backend` và `focusflow-frontend`, tag `sha-<short>` và `staging`.
2. Sửa `docker-compose.prod.yml`: thêm `image: ${BACKEND_IMAGE:-focusflow-backend:local}` cho `backend` và `migrate`, `image: ${FRONTEND_IMAGE:-focusflow-frontend:local}` cho `frontend`, **giữ** `build:` để chạy local vẫn được (`docker compose build`). Trên VM dùng `docker compose pull`.
3. Thêm nhãn OCI (`org.opencontainers.image.revision`, `source`) để truy vết commit → image.

**Hoàn thành khi:** sau merge, GHCR có 2 image tag `sha-xxxx`; `docker compose -f docker-compose.prod.yml config` hợp lệ với cả 2 chế độ.

### WP4 — Hạ tầng staging trên Azure (Ngày 1; Codex viết, người chạy)

Nhánh: `ops/wp04-azure-staging` · Rubric: TC2.2, TC2.6

Tạo thư mục `deploy/azure/`:

1. `provision.sh` (az CLI, idempotent, tham số qua biến môi trường, **không** chứa secret):
   - Resource group `rg-focusflow-staging`, region `southeastasia`.
   - VM Ubuntu 24.04 LTS, size mặc định `Standard_B2s` (cho phép đổi qua biến), đĩa 32–64 GB, SSH key do người dùng cung cấp, tắt đăng nhập mật khẩu.
   - Public IP tĩnh + DNS label → `<label>.southeastasia.cloudapp.azure.com`.
   - NSG: mở 80, 443. Port 22: runner GitHub-hosted có IP động nên CD qua SSH cần mở 22 ra Internet. Mặc định mở 22 cho mọi nguồn **chỉ khi** đã tắt đăng nhập mật khẩu, chỉ cho phép key, có `fail2ban` (biến `SSH_SOURCE`, mặc định `*`; người dùng có thể đặt về IP của mình nếu chỉ deploy thủ công). Ghi trade-off này trong README và addendum ADR.
   - Gắn `cloud-init.yaml`.
   - In ra lệnh `az vm deallocate` để tiết kiệm credit khi không dùng.
2. `cloud-init.yaml`: cài Docker Engine + compose plugin, Caddy (repo chính thức), `ufw` (22/80/443), `fail2ban`, `unattended-upgrades`; tạo user `deploy` (thuộc nhóm docker), thư mục `/opt/focusflow` (chủ `deploy`, quyền 750), swap 2 GB.
3. `Caddyfile` (đặt `/etc/caddy/Caddyfile`):
   ```
   {$FOCUSFLOW_DOMAIN} {
       encode zstd gzip
       reverse_proxy 127.0.0.1:8080 {
           flush_interval -1   # cần cho SSE
       }
       log { output file /var/log/caddy/focusflow.log }
   }
   ```
   Frontend trong `docker-compose.prod.yml` đã bind `127.0.0.1:8080` và nginx đã proxy `/api/` → backend; giữ nguyên.
4. `deploy/azure/README.md`: các bước H3 cho người dùng, ước lượng chi phí (ghi "tra lại trên Azure Pricing Calculator"), cách tắt VM.

**Hoàn thành khi:** người dùng chạy `provision.sh` thành công; `curl -I https://<DOMAIN>` trả 502/200 (Caddy đã có chứng chỉ).

### WP5 — CD tự động, smoke test và rollback (Ngày 2)

Nhánh: `ops/wp05-cd-staging` · Rubric: TC2.6 (Mức 5: ≥ 10 lần deploy tự động, commit → staging ≤ 15 phút, rollback, secret qua nền tảng)

1. `deploy/scripts/deploy.sh <image_tag>` (chạy trên VM, `set -euo pipefail`):
   - Lưu tag đang chạy vào `/opt/focusflow/.previous_tag`.
   - `docker compose -f docker-compose.prod.yml pull` với `BACKEND_IMAGE`/`FRONTEND_IMAGE` = tag mới.
   - `docker compose --profile migrate run --rm migrate` (Alembic `upgrade head`).
   - `docker compose up -d --remove-orphans`.
   - Smoke: lặp tối đa 30 lần × 5 s `curl -fsS https://$FOCUSFLOW_DOMAIN/api/health`; thất bại → gọi `rollback.sh` và thoát mã ≠ 0.
2. `deploy/scripts/rollback.sh`: đọc `.previous_tag`, `up -d` lại tag cũ, smoke lại. Ghi chú: rollback **không** downgrade migration tự động (ghi rõ trong runbook; downgrade là thao tác thủ công có kiểm soát).
3. `.github/workflows/deploy-staging.yml`:
   - Trigger: `workflow_run` của workflow quality (kết luận `success`, branch `main`) + `workflow_dispatch` (input `image_tag` để deploy/rollback thủ công).
   - `environment: staging` (URL hiển thị trên GitHub Deployments → minh chứng số lần deploy).
   - `concurrency: deploy-staging` (không chạy chồng).
   - Bước: nạp SSH key từ secret → `scp` `docker-compose.prod.yml`, `deploy/scripts/*` lên `/opt/focusflow` → render file `/opt/focusflow/.env` từ secrets qua stdin của SSH (quyền 600, **không** echo ra log, dùng `::add-mask::` cho giá trị phái sinh) → chạy `deploy.sh sha-<short>` → bước cuối `curl` health từ runner.
   - Ghi thời điểm commit và thời điểm smoke xanh vào job summary để đo "commit → staging".
4. Secrets/vars trong Environment `staging` (người dùng nhập, H4):
   `STAGING_SSH_HOST`, `STAGING_SSH_USER`, `STAGING_SSH_KEY`, `STAGING_SSH_KNOWN_HOSTS`, `FOCUSFLOW_DOMAIN` (var), `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `REDIS_PASSWORD`, `SECRET_KEY`, `FERNET_KEY`, `CALENDAR_ENCRYPTION_KEY`, `WEBCAL_SALT`, `GHCR_READ_TOKEN` (nếu package private). Biến LLM (`LLM_PROVIDER=gemini`, `LLM_BASE_URL` của CobHub, `LLM_API_KEY`, `LLM_MODEL*`) chỉ là **cấu hình khởi tạo (fallback)** khi admin chưa lưu cấu hình trong DB (WP6); có thể để trống `LLM_API_KEY` và nhập qua giao diện admin. Giá trị cố định cho staging: `PAYMENT_PROVIDER=local_mock`, `CALENDAR_PROVIDER=local_mock` (đến khi H1 xong và redirect URI mới được đăng ký), `BILLING_RELEASE_MODE=FREE_BETA`, `FRONTEND_URL=https://$FOCUSFLOW_DOMAIN`, `BACKEND_CORS_ORIGINS` tương ứng.
   - Tạo `deploy/staging.env.example` liệt kê đủ khóa (giá trị rỗng/placeholder), đối chiếu với biến `:?` bắt buộc trong `docker-compose.prod.yml`.
5. Backup: cron trên VM chạy `scripts/backup_postgres.sh --container focusflow-postgres-prod --retention-days 7` lúc 02:00 ICT. Audit ghi `restore_postgres.sh` bỏ qua `DATABASE_URL` — kiểm tra lại, sửa nếu đúng, có test shell tối thiểu hoặc chạy thử restore vào DB tạm và ghi kết quả vào runbook.

**Hoàn thành khi:** merge một PR nhỏ → staging tự cập nhật, smoke xanh, thời gian commit → staging được ghi; chạy `workflow_dispatch` rollback về tag trước thành công một lần (minh chứng rollback).

### WP6 — Admin cấu hình LLM: provider, base URL, API key, model (Ngày 1–2)

Nhánh: `feat/wp06-admin-ai-provider-config` · Skill: **cả** `focusflow-backend` và `focusflow-frontend` (backend trước, `npm run api:gen` sau) · Rubric: TC2.2, TC2.4, TC2.5
**Điều kiện bắt đầu:** bảng đã được duyệt (04/12/2026) — bắt đầu được ngay. Riêng mục 7 (giá model) chờ người dùng chốt; trong lúc chờ, làm các mục khác và để mục 7 ở trạng thái `TODO(spec)`.

**Mục tiêu:** Admin đổi được nhà cung cấp LLM, base URL, API key và model trên Admin Portal mà không cần sửa `.env` hay restart; **CobHub tiếp tục là cấu hình mặc định**. Mọi lệnh gọi LLM vẫn đi qua Shared AI Harness Runtime và vòng đời quota RESERVE → COMMIT/RELEASE/EXPIRE.

Hiện trạng cần biết:
- `backend/src/shared_kernel/config.py:165-176`: `llm_provider` (mặc định `gemini`), `llm_api_key`, `llm_base_url`, `LLM_MODEL*`, `LLM_THINKING_CONTROL`; `get_settings()` có `@lru_cache` (`config.py:782`) → cấu hình đọc một lần mỗi tiến trình.
- `backend/src/shared_kernel/infrastructure/external_ai/litellm_adapter.py:640-657`: `_validate_provider_config` bắt buộc `LLM_BASE_URL` khi provider `gemini` (CobHub). **Giữ nguyên hành vi này** cho CobHub.
- Admin RBAC: `backend/src/account/presentation/deps.py:349` `get_current_admin_user`; router admin hiện có ở `backend/src/account/presentation/admin_*_router.py`; FE `frontend/src/app/features/admin/`.
- Bảng giá model: `backend/src/account/domain/services/ai_cost_accounting_service.py:80-101`.
- `backend/src/shared_kernel/logging.py:17` đã có danh sách khóa cần che (`llm_api_key`).

**Thiết kế (Codex đối chiếu code thực tế; lệch thì báo trước khi làm):**

1. **Dữ liệu — 1 bảng mới thuộc `shared_kernel`** `ai_provider_configs` (Alembic migration có `upgrade`/`downgrade`, nối sau head hiện tại `0020_review_cycles_revision`):
   `id` UUID PK · `provider` VARCHAR (CHECK ∈ `gemini`, `openai`, `anthropic`; `gemini` + `base_url` = chế độ CobHub) · `base_url` VARCHAR NULL · `api_key_encrypted` TEXT NULL (Fernet, khóa `FERNET_KEY` như OAuth token) · `api_key_last4` VARCHAR(4) NULL · `model` · `model_low` · `model_medium` · `model_high` (NULL được) · `thinking_control` (CHECK ∈ `model_suffix`, `param`) · `is_active` BOOL · `version` INT (optimistic locking) · `updated_by_user_id` UUID (**không** FK sang `users` vì khác context) · `created_at`, `updated_at` TIMESTAMPTZ.
   Partial unique index: tối đa 1 bản ghi `is_active = true`. Bản ghi cũ giữ lại (`is_active = false`) làm lịch sử thay đổi.
   Cập nhật `docs/database/schema.sql` **bằng quy trình dump sau `alembic upgrade head`** (không sửa tay), `docs/database/data-dictionary.md`, ERD/DBML. Ghi đề xuất cập nhật số bảng (36 → 37, `shared_kernel` 4 → 5) vào `docs/srs/proposals/2026-12-admin-ai-provider-config.md` — **không** sửa AGENTS.md/SRS/ADR trực tiếp.

2. **Domain (`shared_kernel/domain`, thuần Python):** value object `AIProviderConfig` + validator tất định:
   - CobHub (`gemini`): bắt buộc `base_url`, khuyến nghị `thinking_control = model_suffix` với `model_low/medium/high`.
   - `openai`/`anthropic`/`gemini` gọi trực tiếp: bắt buộc API key, `thinking_control = param`, `model` bắt buộc.
   - `base_url`: chỉ `https://`; cho phép `http://` **chỉ** khi host là `localhost`/`127.0.0.1`/`host.docker.internal` và `ENVIRONMENT != production`. Chặn link-local/metadata (`169.254.0.0/16`, đặc biệt `169.254.169.254` — Azure IMDS) và dải private khi production — tái dùng SSRF guard đang dùng cho nạp URL RAG nếu có.
   - Unit test bao phủ mọi nhánh (ca âm, ca biên).

3. **Nguồn cấu hình hiệu lực (resolver, `shared_kernel/application` + port):** thứ tự ưu tiên
   (1) biến `AI_CONFIG_SOURCE=env` hoặc `LLM_PROVIDER=mock` → luôn dùng env (giữ CI/golden eval offline với mock, không bị DB ghi đè);
   (2) bản ghi `is_active` trong DB;
   (3) env (CobHub hiện tại) làm fallback.
   Cache trong tiến trình có TTL ngắn (mặc định 15 s, cấu hình được) + khóa phiên bản trên Redis (`ai_provider_config:version`) tăng mỗi lần lưu, để API, Taskiq worker và scheduler (các tiến trình Supervisord khác nhau) nhận cấu hình mới trong ≤ 15 s mà không restart. `LiteLLMAdapter` lấy cấu hình qua resolver cho **mỗi lượt gọi**, không đọc trực tiếp `get_settings()` cho các trường LLM. Một workflow đang chạy giữ cấu hình đã chụp lúc bắt đầu (ghi vào `workflow_runs` nếu đã có cột phù hợp; nếu không, ghi vào log/observability) để không đổi model giữa chừng.

4. **Use case (`shared_kernel/application`):** `GetActiveAIProviderConfig`, `UpdateAIProviderConfig` (qua `AsyncUnitOfWork`, kiểm `version`, để trống API key = giữ key cũ, có cờ `clear_api_key`), `ListAIProviderConfigHistory`, `TestAIProviderConnection` (gửi prompt tối thiểu qua `LLMProviderPort` với cấu hình *đang nhập chưa lưu*, timeout 15 s, trả về `ok`, `latency_ms`, `model`, thông báo lỗi đã làm sạch; **không** trừ quota người học, ghi `ai_usage_logs` dưới dạng hoạt động hệ thống/admin nếu schema cho phép, nếu không thì chỉ ghi log có cấu trúc).

5. **API (presentation, chỉ admin):** đặt router theo pattern admin hiện có; nếu import-linter không cho `account` presentation gọi use case `shared_kernel` thì đặt router trong `shared_kernel/presentation` và chỉ dùng `get_current_admin_user` qua `deps.py` — **chạy `lint-imports` để quyết, không sửa contract**.
   - `GET /api/v1/admin/ai-provider-config` → cấu hình hiệu lực + nguồn (`DATABASE`/`ENV`) + `api_key_last4`; **không bao giờ** trả key hay ciphertext.
   - `PUT /api/v1/admin/ai-provider-config` (body có `version`; 409 khi lệch).
   - `POST /api/v1/admin/ai-provider-config/test` (rate limit, ví dụ 5 lần/phút/admin).
   - `GET /api/v1/admin/ai-provider-config/history`.
   - Người không phải admin: theo pattern admin hiện có (403/404 nhất quán với các router admin khác).
   - Log mỗi lần đổi: admin id, provider, model, base_url host, `api_key_last4` — **không** log key; thêm `api_key`, `api_key_encrypted` vào danh sách che ở `shared_kernel/logging.py`.

6. **Frontend (`features/admin`, Angular standalone + OnPush + signals, PrimeNG, Tailwind, tiếng Việt):** trang "Cấu hình AI" trong Admin Portal:
   - Form: nhà cung cấp (CobHub / Gemini / OpenAI / Anthropic), Base URL, API key (ô password; hiển thị `••••abcd`; nút "Thay khóa"), model + 3 model theo mức suy luận (chỉ hiện khi CobHub), chế độ thinking.
   - Nút "Kiểm tra kết nối" (hiện độ trễ, model, lỗi) — chỉ cho phép "Lưu" khi kiểm tra gần nhất thành công hoặc admin xác nhận "Lưu dù chưa kiểm tra" (ConfirmDialog).
   - Huy hiệu nguồn cấu hình (DB / Env), bảng lịch sử thay đổi.
   - Trạng thái loading/empty/error/offline; xử lý 409 (tải lại, báo người khác vừa sửa); a11y (label, aria, focus), responsive 375–1024 px, dark mode.
   - Kiểu dữ liệu chỉ lấy từ `schema.d.ts` sau `npm run api:gen`; không `any`; `withCredentials`.

7. **Bảng giá theo từng model — sửa lỗi ghi nhận chi phí (bổ sung 04/12/2026):**
   - **Lỗi hiện tại:** `backend/src/account/domain/services/ai_cost_accounting_service.py` (`get_pricing_schedule`) gán mọi `gemini-4-hydrogen*` vào `GEMINI_3_8_FLASH_STANDARD_SCHEDULE` ($0.75 / $3.75 mỗi 1M token), và **mọi model không nhận diện được cũng rơi về lịch giá 3.8 Flash**. Giá standard của Gemini 4 Hydrogen là **$1.50 input / $7.50 output** (cached input $0.075; output đã gồm thinking token) → chi phí đang bị ghi thấp ~50%.
   - **Viết test tái hiện trước** (domain, thuần Python): `gemini-4-hydrogen-medium` tại ngày 2026-12-04 phải ra $1.50 / $7.50; model lạ phải báo "không có giá", không được âm thầm dùng giá 3.8 Flash.
   - **Sửa:** registry giá theo **từng model** (khóa = canonical model, chuẩn hóa hậu tố `-low/-medium/-high` của CobHub về cùng model gốc), mỗi mục có `input`, `cached_input`, `output`, `effective_start_date`, `effective_end_date`, `source` (URL trang giá), `gateway_cost_status` (giữ `UNVERIFIED` cho CobHub). Thêm mục `gemini-4-hydrogen` (standard $1.50/$0.075/$7.50, ghi nguồn và ngày bắt đầu có bằng chứng; hiện xác minh ngày 04/12/2026, không tự suy diễn ngày ra mắt). Giữ nguyên lịch `LEGACY` và `gemini-3.8-flash` cho dữ liệu lịch sử (không viết lại số liệu cũ trong DB).
   - **Không fallback âm thầm:** model không có trong registry và không có giá admin nhập → `UnknownModelPricing` (domain exception). Theo quyết định người dùng 04/12/2026, use case lưu cấu hình (mục 4) **cho lưu và đánh dấu UNPRICED** khi chưa có giá; admin có thể nhập đủ giá input/cached/output mỗi 1M token (lưu kèm bản ghi `ai_provider_configs`, thêm cột `input_price_per_million`, `cached_input_price_per_million`, `output_price_per_million` NUMERIC NULL). Cost accounting tra: giá admin nhập cho cấu hình đang chạy → registry → lỗi có log cảnh báo (không chặn lượt gọi LLM của người học; ghi `cost_status = UNPRICED` vào log quan sát). Không coi giá trị 0 lưu trong cột chi phí bắt buộc là miễn phí: metadata UNPRICED và báo cáo tổng phải đánh dấu chưa đầy đủ.
   - **Tác động báo cáo:** liệt kê trong PR các tài liệu có số chi phí tuyệt đối tính bằng lịch giá sai (ví dụ `docs/reports/def17-ai-cost-accounting-final-report.md`, `docs/experiments/` có trường cost) và tạo `docs/reports/cost-pricing-correction-2026-12.md`: bảng "trước / sau" tính lại **từ token đã ghi nhận** (không bịa token), nêu rõ các tỉ lệ tương đối (ví dụ −27,2% chi phí trong gate ablation) có bị ảnh hưởng hay không. Không sửa số trong báo cáo gốc; chỉ thêm ghi chú trỏ tới báo cáo đính chính.
   - **Giao diện admin:** hiển thị giá đang áp dụng (nguồn: registry hay admin nhập) cạnh mỗi ô model; ô nhập giá là tùy chọn; nếu nhập phải đủ ba mức. Không bắt buộc giá để lưu model lạ.
   - Tham khảo giá các model có thể dùng sau này (chỉ để điền registry khi người dùng yêu cầu, **không** đổi model): Gemini 3.6 Flash $0.75/$3.75 (khuyến mãi đến 31/12/2026, từ 01/01/2027 là $1.50/$7.50), Gemini 3.5 Flash-Lite $0.30/$2.50, Gemini 2.5 Flash-Lite $0.10/$0.40 — nguồn tổng hợp benchlm.ai (kiểm 23/10/2026); phải đối chiếu trang giá chính thức trước khi thêm.

8. **Kiểm thử:**
   - Unit: validator, resolver (ưu tiên env/mock > DB > env fallback), cache + version invalidation, mã hóa/giải mã, che key.
   - Integration (PostgreSQL thật như các test integration hiện có): lưu → cột `api_key_encrypted` không chứa plaintext; partial unique index; optimistic locking 409; migration `upgrade` → `downgrade` → `upgrade` sạch.
   - API: admin vs learner; GET không bao giờ có trường key; test endpoint với adapter giả.
   - FE Vitest: form validation, ẩn/hiện trường theo provider, luồng test → lưu, xử lý 409.
   - Golden eval/CI vẫn offline với mock (xác nhận bằng test rằng `LLM_PROVIDER=mock` bỏ qua DB).
   - Chạy đầy đủ cổng backend + frontend + `scripts/check-api-contract.sh`; báo breaking change OpenAPI (nếu có) trong PR.

9. **Tài liệu:** đề xuất UC mới (ví dụ `UC-ADMIN-AI-CONFIG`, thuộc phân hệ Quản trị) có acceptance criteria trong `docs/srs/proposals/2026-12-admin-ai-provider-config.md`; sequence diagram "Admin đổi cấu hình LLM → worker nhận cấu hình mới" trong `docs/architecture/`; cập nhật `docs/architecture/ai-learning-intelligence-harness.md` mục nguồn cấu hình.

**Hoàn thành khi:** sau deploy, khi bảng `ai_provider_configs` còn rỗng, hệ thống vẫn gọi `gemini-4-hydrogen` qua CobHub (kiểm `ai_usage_logs.model_name`) và chi phí được tính theo $1.50/$7.50; khi người dùng (không phải Codex) đổi model CobHub trên giao diện → trong ≤ 15 s lượt sinh roadmap tiếp theo dùng model mới (thấy trong `ai_usage_logs.model_name`) mà không restart; API key không xuất hiện ở response, log hay DB plaintext; toàn bộ cổng chất lượng xanh.

### WP7 — Tài liệu vận hành và thiết kế triển khai (Ngày 2)

Nhánh: `docs/wp07-ops-docs` · Rubric: TC2.1 (≥ 4 loại sơ đồ khớp code), TC2.4 (tài liệu cho người tiếp nhận), TC2.6

1. `docs/operations/staging-runbook.md`: kiến trúc, cách deploy/rollback/backup/restore, xem log (`docker compose logs`, `/var/log/caddy`), xoay secret, tắt VM, xử lý sự cố thường gặp. Mọi lệnh phải chạy được.
2. `docs/architecture/deployment-diagram.puml` (+ ảnh PNG/SVG xuất ra `docs/architecture/images/`): Internet → Caddy (VM Azure) → nginx frontend → backend (Uvicorn + Taskiq worker + scheduler qua Supervisord) → PostgreSQL 16/pgvector, Redis 7; GitHub Actions → GHCR → SSH; UptimeRobot. Tên service khớp đúng `docker-compose.prod.yml`.
3. `docs/architecture/cicd-pipeline.md`: sơ đồ các chặng (build → lint/static → test → security scan → package → deploy → smoke → monitor), mỗi chặng trỏ tới job YAML cụ thể.
4. `docs/decisions/proposals/ADR-006-addendum-azure-vm-staging.md`: đề xuất bổ sung ADR-006 (ADR ghi "Cloud PaaS UAT"; thực tế chọn IaaS VM + Docker Compose vì: đủ 6 dịch vụ gồm worker/scheduler + pgvector, thời gian 3 ngày, chi phí trong credit sinh viên; phương án đã cân nhắc: App Service multi-container, Container Apps, Azure Database for PostgreSQL). **Không** sửa file ADR-006 gốc.
5. Cập nhật `README.md`: mục "Triển khai staging" trỏ runbook; sửa Quickstart không còn phụ thuộc `127.0.0.1:8045` (mặc định `LLM_PROVIDER=mock`).

**Hoàn thành khi:** người không trong nhóm làm theo runbook dựng lại được staging (thành viên thứ 2 thử, ghi kết quả).

### WP8 — Bộ công cụ thực nghiệm người dùng (Ngày 1–2; dữ liệu do người thật nhập)

Nhánh: `docs/wp08-usability-kit` · Rubric: TC2.7, TC1

Tạo `docs/testing/usability/`:

1. `protocol.md`: mục tiêu, nhóm đối tượng (người tự học có mục tiêu/kỳ thi; ghi rõ tiêu chí tuyển, loại trừ thành viên nhóm), hình thức (online, think-aloud, 30–40 phút), đạo đức (đồng ý tham gia, ẩn danh mã `P01..Pnn`, không thu PII ngoài mã), chỉ số xác định trước: Task Success Rate, thời gian hoàn thành, số lỗi, SUS; ngưỡng mục tiêu TSR ≥ 90%, SUS ≥ 80.
2. `tasks.md`: 5 tác vụ bám luồng chính, mỗi tác vụ có tiêu chí thành công quan sát được:
   T1 đăng ký + cấu hình giờ rảnh · T2 tạo mục tiêu và duyệt lộ trình AI · T3 xem và Apply bản nháp lịch · T4 học một phiên trong Study Workspace và check-in · T5 tạm dừng/bỏ lỡ một buổi và xử lý dời lịch (Domino/Recovery).
3. `sus-vi.md`: 10 câu SUS chuẩn (bản tiếng Việt, ghi nguồn Brooke 1996), thang 1–5.
4. `consent.md`: mẫu đồng ý ngắn.
5. `results-template.csv`: cột `participant_id, round, task_id, success, time_sec, errors, sus_q1..sus_q10, notes`.
6. `scripts/usability/compute_metrics.py` (Python chuẩn, không thư viện ngoài): đọc CSV → TSR theo tác vụ/vòng, SUS theo công thức chuẩn, so sánh vòng 1 vs vòng 2; có unit test với **dữ liệu mẫu ghi rõ là `FIXTURE`** trong `backend/tests/...` hoặc `scripts/usability/tests/`.
7. `report-template.md`: khung báo cáo (phương pháp, người tham gia ẩn danh, kết quả, vấn đề phát hiện, cải tiến đã làm, so sánh trước–sau, hạn chế).
8. Khảo sát nhu cầu TC1: `docs/survey/google-form-questions.md` (giữ bộ câu Q01–Q11 hiện có). Đổi tên hoặc thêm README cho `docs/survey/mo-phong-tham-chieu-30.csv` ghi rõ **dữ liệu mô phỏng, không dùng làm minh chứng**; dữ liệu thật lưu file khác `khao-sat-thuc-<ngay>.csv`.

**Cấm:** điền bất kỳ kết quả nào vào báo cáo thật. Codex chỉ chạy `compute_metrics.py` trên CSV người dùng cung cấp.

### WP9 — Minh chứng làm chủ AI (Ngày 3)

Nhánh: `docs/wp09-ai-usage-log` · Rubric: TC2.3 (Mức 5), G3, G4

1. Mở rộng `docs/ai-usage-log.md` theo mẫu rubric: công cụ (Codex, Claude Code, …), phạm vi, prompt chính, phần mã AI sinh, phần sinh viên sửa — cho các đợt đã có minh chứng trong `docs/reports/`, `docs/audits/`.
2. Bảng **≥ 5 lỗi/ảo giác của AI đã phát hiện**, mỗi dòng: mô tả, cách phát hiện, nguyên nhân, cách sửa, **commit hash có thật** (kiểm bằng `git cat-file -e <hash>` trước khi ghi). Ứng viên có sẵn trong audit: 4 trích dẫn học thuật bịa/sai (RFC 5545 tác giả sai, DOI Science sai, số liệu SO 2023, số liệu CHI'05), sai mô tả mật mã `Fernet = AES-256-GCM` trong ADR-008, `BUG-W4-01..03`. Lỗi nào chưa có commit sửa thì ghi "chưa sửa" — không bịa hash.
3. Phần "Quy trình kiểm soát đầu ra AI": checklist review, đối chiếu tài liệu chính thức, kiểm giấy phép, kiểm dữ liệu nhạy cảm trong prompt — trỏ tới cổng CI tương ứng (gitleaks, golden eval, import-linter).
4. Không sửa nội dung SRS/ADR để vá trích dẫn; lập `docs/decisions/proposals/citation-fixes.md` liệt kê vị trí và nguồn đúng để nhóm duyệt.

### WP10 — Đóng gói minh chứng rubric (Ngày 3)

Nhánh: `docs/wp10-evidence-index` · Rubric: Mục 8 (12 hồ sơ)

1. `docs/evidence/README.md`: bảng 12 hồ sơ Mục 8 → đường dẫn file/URL/run ID thật, trạng thái (Có / Thiếu / Cần chữ ký). Không đánh dấu "Có" khi chưa có file.
2. Thu thập tự động: link các run CI xanh, số lần deploy (GitHub Deployments API: `gh api repos/<owner>/<repo>/deployments`), tỉ lệ PR có review (`gh pr list --state all --json reviews`), coverage BE/FE (artifact), tuần có commit (`git log --format=%ad --date=format:%G-W%V`). Viết `scripts/evidence/collect.sh` để tái lập các số này.
3. Ảnh chụp minh chứng (pipeline, coverage, UptimeRobot, staging) lưu `docs/evidence/rubric-v2/` — người dùng chụp, Codex chỉ đặt chỗ và đánh số.

## 3. Lịch 3 ngày

| Ngày | Codex | Thành viên A (Thắng) | Thành viên B (Duẩn) |
|---|---|---|---|
| **1** | WP1 → WP2 → WP4 (viết script) → WP8 (bộ công cụ) → WP6 phần backend (sau khi H5b duyệt) | H1, H2, H3 (chạy provision), H4, H5, H5b | H7 (Form khảo sát, tuyển 10–12 người), review PR WP1/WP2 |
| **2** | WP3 → WP5 → WP6 phần frontend + test → WP7 | Chạy CD lần đầu, sửa sự cố staging, H6 | Vòng thực nghiệm 1 (5–6 người, sáng/chiều), tổng hợp vấn đề; review PR |
| **2 tối** | Sửa 3–5 vấn đề lớn nhất từ vòng 1 (mỗi sửa một PR nhỏ → mỗi PR là một lần deploy tự động) | Review/merge | Nhập dữ liệu vòng 1 vào CSV |
| **3** | WP9 → WP10; chạy `compute_metrics.py` trên dữ liệu thật | Slide, demo script, chuẩn bị vấn đáp | Vòng thực nghiệm 2 (cùng tác vụ, người mới), báo cáo trước–sau |

## 4. Tiêu chí nghiệm thu cuối (đo được)

- [ ] CI trên `main` xanh ở lần chạy cuối; pipeline có ≥ 6 chặng: build, lint/static, test, security scan (gitleaks + dependency + image), package (GHCR), deploy + smoke.
- [ ] ≥ 10 lần deploy tự động lên staging trải trong Ngày 2–3 (đếm từ GitHub Deployments), ≥ 1 lần rollback thành công.
- [ ] Thời gian commit → staging ≤ 15 phút (lấy từ job summary).
- [ ] UptimeRobot hoạt động, có ít nhất một email cảnh báo thử (tắt container 2 phút rồi bật lại).
- [ ] Báo cáo gitleaks 0 phát hiện trên `main`; pip-audit/pnpm audit không còn high/critical chưa xử lý.
- [ ] Staging HTTPS công khai gọi LLM thật qua CobHub; payment/calendar ở chế độ mock có ghi chú.
- [ ] Admin đổi provider/model/API key trên giao diện, có hiệu lực ≤ 15 s không restart; key không lộ ở response/log/DB plaintext; migration upgrade/downgrade sạch.
- [ ] Model đang chạy vẫn là `gemini-4-hydrogen` qua CobHub (chưa ai đổi trên admin); chi phí Hydrogen tính đúng $1.50/$7.50; model không có giá không còn rơi âm thầm về giá 3.8 Flash; có `docs/reports/cost-pricing-correction-2026-12.md`.
- [ ] Bộ công cụ thực nghiệm đầy đủ; dữ liệu vòng 1 và 2 là của người thật, `compute_metrics.py` tính ra TSR/SUS.
- [ ] `docs/ai-usage-log.md` có ≥ 5 lỗi AI với commit hash kiểm được.
- [ ] Mọi PR của Codex có review của thành viên còn lại trước khi merge.
- [ ] `docs/evidence/README.md` phản ánh đúng trạng thái 12 hồ sơ.

## 5. Ngoài phạm vi (không làm trong 3 ngày)

Tính năng nghiệp vụ mới (trừ WP6); thay đổi schema/migration (trừ bảng `ai_provider_configs` của WP6 khi đã duyệt); viết lại SRS hoặc đồng bộ toàn bộ 47 UC; chuyển sang PaaS/Kubernetes; thanh toán thật; Google Calendar thật (trừ khi H1 xong sớm); viết tiểu luận (người làm).

## 6. Khi gặp tình huống không rõ

Dừng và hỏi người dùng nếu: cần tạo/xóa tài nguyên cloud, cần secret, thay đổi ảnh hưởng dữ liệu hoặc quyền truy cập, một cổng chất lượng chỉ có thể xanh bằng cách nới ngưỡng, hoặc phát hiện mâu thuẫn SRS/ADR (xử lý theo AGENTS.md mục 3 và báo rõ).
