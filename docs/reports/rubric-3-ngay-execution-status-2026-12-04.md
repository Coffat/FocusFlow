# Trạng thái thực thi plan Rubric 3 ngày — 04/12/2026

**Đã triển khai thêm các phần code có thể làm trong phiên; chưa nghiệm thu toàn bộ plan.** Chưa tạo commit/PR, CI run mới, VM hoặc deployment. Không tạo dữ liệu khảo sát, chữ ký, ảnh staging hoặc hash giả.

## Trạng thái từng WP

| WP | Đã thực hiện | Còn thiếu để nghiệm thu |
|---|---|---|
| WP1 | Docker frozen lock; perf median 200 sau warm-up, chạy riêng không coverage; 18 test FE cũ được đối soát nhãn/inline; sửa production gate dùng chính sách cache CI | E2E Workflow 7/9, Apply 500, Quick Drawer, manual proposal 500 chưa tái hiện do Docker; PR/main chưa xanh |
| WP2 | quality.yml có gitleaks full history, pip-audit, pnpm audit, Trivy và jscpd; allowlist chỉ chuỗi đã che; actionlint xanh | Local scan có 15 findings thật; chưa có dependency/image scan sạch hoặc CI artifact mới |
| WP3 | Build/scan image, chuyển image artifact đã scan sang job publish sau mọi gate; GHCR tags SHA/staging, OCI labels; compose giữ build và thêm image | Chưa build/publish GHCR thật do Docker/Git và gates còn chặn |
| WP4 | Provision az, cloud-init Docker/Caddy/UFW/fail2ban/swap, UTC cron backup, README, Caddyfile; 6 tests stub | H3 chưa tạo VM/TLS; không chạy tài nguyên tính phí thay người dùng |
| WP5 | Deploy/rollback có flock, migration, health, ghi tag sau thành công; SSH host pin, renderer stdin JSON/file 600; backup cron; sửa restore DATABASE_URL và SQL identifier | H4 chưa có Environment/secrets; chưa deploy, smoke hay rollback VM thật; chưa restore DB thật |
| WP6 | Backend domain/use case/repository/migrations 0021 + 0022; 4 API admin; Fernet key, last4; optimistic lock; resolver cache/version và workflow snapshot; UI admin + 7 tests; generated types; prompt registry/harness probe; registry Hydrogen, optional prices theo workflow, cho lưu UNPRICED và summary/dashboard incomplete. | H5b đã chốt. Chưa migration round-trip, dump schema, SLA worker 15 giây hay a11y/browser thực tế |
| WP7 | Runbook, PUML/DOT/SVG deployment, pipeline mapping, proposal addendum ADR-006, README Quickstart mock | Chưa diễn tập người thứ hai và đối chiếu môi trường live |
| WP8 | Protocol, tasks, SUS, consent, CSV rỗng, report template, compute_metrics, nhãn mô phỏng; 11 tests FIXTURE | Form gốc Q01–Q11 chưa đọc được; chưa có dữ liệu hai vòng người thật |
| WP9 | Mở rộng log theo WP, phân tích >5 lỗi AI/test/code, proposal citation fixes, nguồn đã đối soát | Chưa có commit sửa thật và review của sinh viên; chưa đạt ≥5 lỗi đã sửa có hash kiểm được |
| WP10 | Index 12 hồ sơ; collect phân trang và success statuses; loại self/bot review; pin GitHub hostname; snapshot metadata thật; chỗ đặt ảnh | Chưa có ảnh/chữ ký, coverage CI mới, staging/monitor hoặc minh chứng 10 deploy |

Bản ghi kiểm chứng local mới nhất: [local-validation-2026-12-04.json](../evidence/rubric-v2/local-validation-2026-12-04.json). Đây không phải CI artifact hay xác nhận code đã commit.

## Kiểm chứng thực tế

| Kiểm tra | Kết quả |
|---|---|
| scripts/quality-gates.sh backend-static | **Pass**, Ruff sạch, 598 files formatted, mypy 392 source files, 5 import contracts kept |
| scripts/quality-gates.sh frontend-static | **Pass**, lint + **958/958 tests** + production build, summary status success |
| Production build Node 22, CI=true | **Pass**, đầy đủ optimization/budget; không hạ ngưỡng |
| Backend suite tests/unit + tests/ai_evals, not perf | **1.244 passed, 11 failed, 1 skipped, 1 deselected** ở lần full gần nhất; 11 lỗi đều phụ thuộc DB/Redis chưa chạy |
| Coverage gate 3 modules lõi | **95,45%**, giữ fail-under 95; không phải coverage toàn bộ repo |
| Nhóm backend pricing/config/probe/DEF-17 | **46 passed**; gồm UNPRICED, quotes theo workflow, cache, role/409, secret không echo và không chuyển key cũ sang host mới |
| Nhóm hồi quy architecture/prompt/embedding/adapter | 83 passed, 1 skipped sẵn có; đã loại ảnh hưởng proxy SOCKS của phiên khỏi process test, không đổi sản phẩm/gate |
| Migration 0022 giá tùy chọn | **Pass SQL offline upgrade/downgrade**, chưa chạy PostgreSQL thật; CHECK đủ ba giá hoặc tất cả NULL |
| Perf pedagogy | 1 passed không coverage, giữ median <2 ms |
| Công cụ deployment/provision/restore/evidence/usability | **37 tests passed**, toàn bộ là FIXTURE/stub, không phải cloud/UAT |
| check-api-contract.sh | **Pass**, OpenAPI mới và schema.d.ts khớp |
| actionlint 1.7.12 | **Pass** cho quality.yml và deploy-staging.yml |
| Compose prod config | **Pass** cả local build và registry image; kiểm round-trip key có dollar/quote/backslash qua interpolation environment bằng FIXTURE |
| Migration 0021 | SQL upgrade và downgrade sinh được offline; metadata ORM có 37 bảng; **chưa chạy DB** |
| PostgreSQL integration mới | **Chưa pass**: connection refused localhost:5432; test dùng schema transaction riêng, không đụng config có sẵn |
| Gitleaks 8.24.2 local | **15 findings / 184 commits**, không sạch, không che secret thật |
| jscpd 4.0.5 local | **2,77%**, 4.029 duplicated lines / 145.315 lines, 325 clones, 707 sources; advisory |
| git diff --check, bash syntax, cloud-init YAML/bootstrap | **Pass** ở lần kiểm cuối |

Backend full suite được chạy trên venv có sẵn Python **3.14.6** vì chưa dựng lại Python 3.12 trong phiên; CI vẫn dùng 3.12. Ba ca không truy cập PostgreSQL: quota cost, dashboard authenticated, outer quota cancellation. Tám biến thể direct register nhận RATE_LIMITER_UNAVAILABLE vì Redis. Không sửa test hoặc tắt rate limit để làm các ca này xanh. Lần full mới nhất đã bao gồm các regression bảo mật và chính sách UNPRICED. Hai test giá cũ ban đầu còn đỏ do kỳ vọng Flash cho Hydrogen và fallback model trống; đã sửa kỳ vọng theo nguồn/chính sách rồi chạy lại toàn bộ, không bỏ test.

Production build ban đầu SIGABRT ở cả thử Node hiện tại/Node 22. Crash report có native LMDB EnvWrap::openEnv và invalid free; Angular code mặc định chỉ bật disk cache ở môi trường local. CI=true tránh disk cache đó và build hoàn tất. Chỉ thay chính sách cache trong release check, giữ nguyên optimization và budgets; không xóa cache người dùng. Cả frontend-static gate sau sửa và build Node 22 đều thành công.

## WP6: hành vi và giới hạn

- Route mới `/admin/ai-config`; API GET/PUT `/api/v1/admin/ai-provider-config`, GET history, POST test. Thay đổi OpenAPI là **bổ sung endpoint**, chưa ghi nhận breaking change endpoint cũ.
- Key mã hóa Fernet; GET/history chỉ last4; lỗi 422 không echo raw input secret; lỗi provider chỉ trả thông báo chung. Blank key cùng provider/host giữ key cũ, kể cả env ở lần lưu đầu. Đổi provider/host phải nhập lại key hoặc clear, tránh gửi key cũ sang đích khác.
- POST test rate limit 5/phút/admin, 15 giây, đi qua AIExecutionManager, prompt registry admin-ai-connection-probe@1.0.0; không trừ quota người học. Prompt inventory/lock tăng từ 10 lên 11, detector không bị nới.
- Runtime ưu tiên mock/env override, sau đó DB active, rồi env khi bảng rỗng. Cache ≤15 giây và Redis version; composition root resolve một snapshot cho mỗi workflow, adapter giữ nguyên snapshot. Chưa đo SLA trên nhiều process thật.
- Migration bảng rỗng sau head 0020; không seed model mới. Default vẫn Hydrogen/CobHub; prod compose đã được đồng bộ từ default 3.8 cũ. Không chỉnh `.env` thật, không gọi LLM thật trong đợt này.
- DBML/PUML/data dictionary có phụ lục 0021/0022; schema.sql **chưa bị sửa tay**. Có scripts/dump_schema.sh để dump sau khi migration thật. Các con số baseline cũ 35 bảng trong tài liệu chưa được đồng bộ toàn bộ.
- H5b đã chốt: cho lưu model chưa có giá với UNPRICED. Đã sửa registry, optional price columns/UI/API; quote chụp theo version/workflow, chỉ áp đúng canonical upstream model; metadata warning và summary incomplete, không coi placeholder 0 là miễn phí. [Báo cáo đối soát chi phí](cost-pricing-correction-2026-12.md) nêu rate Hydrogen đã xác minh nguồn chính thức và lý do không được nhân đôi toàn bộ experiment.
- Bootstrap staging cho phép key rỗng trong renderer/compose, source auto, giữ Hydrogen. Cần nhập key admin trước khi gọi dịch vụ yêu cầu xác thực. UI giá đã có; a11y/Lighthouse và responsive bằng browser chưa nghiệm thu.

## Minh chứng GitHub

Snapshot `docs/evidence/rubric-v2/github-metadata-2026-12-04.json`, HEAD `f8021e7ca760040db846b564f48d00e09806e43c`:

- 28 PR; 14 có submitted review không phải bot và không phải tác giả (50%). Chưa xác minh reviewer là thành viên thứ hai của nhóm.
- 10 tuần có commit; chưa có mốc kỳ để tính phần trăm tuần.
- **0 staging deployment thành công**, không dùng tổng record thay success status.
- Danh sách GitHub Environments trả về `[]`: chưa có staging environment ở thời điểm kiểm. CI mới chưa chạy vì code chưa commit/push; run main đã kiểm gần nhất 47107755539 vẫn failure.

Một lượt collector bị automatic approval review chặn do báo unexpected host cafe.github.com. Không tìm thấy host đó trong script hoặc GH_HOST. Đã ghim rõ `--hostname github.com` trên mọi gh call, thêm kiểm trong stub tests, rồi thu lại thành công qua host được cho phép. Không chuyển dữ liệu tới host bị chặn, không cần nới phạm vi mạng.

## Phần còn chặn và việc tiếp theo

1. **Git chỉ đọc**: không tạo được refs, chưa stage/commit/PR. Working tree có nhiều thay đổi từ trước; giữ nguyên, không reset/stash hoặc commit gom phần của người dùng. Khi có phiên ghi Git, cần tách đúng WP và review chéo, không tự merge.
2. **Docker chưa hoạt động**: CLI start bị chặn khi ghi log ngoài workspace; thử mở app không thành công; thao tác UI sau đó bị người dùng hủy. Chưa có socket Docker. Cần Docker/PostgreSQL/Redis chạy được để tái hiện các E2E, migration round-trip và dump schema.
3. **Security gate thực sự đỏ**: rotate secret cần H1; full-history scan vẫn thấy secret sau rotate. H2 cần nhóm quyết định remediation lịch sử; không rewrite hoặc allowlist secret thật để qua gate.
4. **H3/H4/H5/H6**: provision/credit approval, Environment và secrets, CobHub HTTPS reachable từ VM, SMTP, UptimeRobot/email cảnh báo thật. Chưa có VM để thực hiện deploy/rollback hay kiểm chứng đường đi LLM.
5. **Đối soát lịch sử**: H5b đã đóng, chính sách UNPRICED được duyệt và triển khai; còn thiếu hóa đơn/telemetry lịch sử đủ chứng cứ cho đính chính thực nghiệm.
6. **H7/H8/H9**: Form gốc, người dùng thật hai vòng, review PR và chữ ký. Template/FIXTURE không thay thế những bước này.

Các file chính: .github/workflows/{quality.yml,deploy-staging.yml}; deploy/{azure,scripts,staging.env.example}; backend migrations 0021/0022 và các module ai_provider_config/ai_config_resolver; admin API; frontend admin page/service/types/tests; scripts/{restore_postgres.sh,postgres_env.py,dump_schema.sh,evidence,usability}; docs/operations/staging-runbook.md; docs/architecture/{cicd-pipeline.md,deployment-diagram.*}; docs/srs/proposals/2026-12-admin-ai-provider-config.md; docs/decisions/proposals; docs/evidence.

Artifact local ở artifacts/quality, artifacts/evidence và artifacts/duplication; đây không phải artifact CI. Tóm tắt gitleaks/jscpd và GitHub metadata đã lưu trong docs/evidence. SVG deployment được render bằng Graphviz từ DOT companion, PUML mô tả cùng topology. Chưa có ảnh staging thật hoặc diễn tập người thứ hai.
