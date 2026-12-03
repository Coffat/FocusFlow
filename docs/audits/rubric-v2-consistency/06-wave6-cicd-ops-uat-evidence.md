# Báo cáo Kiểm toán Đợt 6 (Wave 6): CI/CD, Vận hành, Thực nghiệm Người dùng, Luận văn & Sẵn sàng Bảo vệ (TC2.6, TC2.7, TC4, TC6, TC3/TC5)

> **Ngày kiểm toán:** 2026-12-01  
> **Nhánh / Commit:** `feat/email-templates` (`HEAD 8367d91`)  
> **Chế độ:** Audit-only (100% read-only, không sửa/thêm/xóa bất kỳ file gốc nào)  
> **Khung đối chiếu:** `docs/Rubric_Do_An_Mon_Hoc_CNPM_v2.docx.md` (TC2.6 [Gate G6], TC2.7 [Gate G7], TC3, TC4, TC5 & Mục 6 [V0–V4], TC6, Hồ sơ STT 9–12)

---

## 1. Phạm vi Kiểm toán Đợt 6

| Nhóm kiểm toán | Tệp / Phạm vi đã kiểm tra |
|---|---|
| **A. CI/CD, Docker & Hạ tầng Ops (TC2.6 / G6)** | `.github/workflows/quality.yml`, 4 file `docker-compose*.yml`, `backend/{Dockerfile,entrypoint.sh,supervisord*.conf,src/main.py,src/shared_kernel/logging.py}`, `frontend/{Dockerfile*,nginx*.conf}`, `.env*.example`, toàn bộ `scripts/*` |
| **B. 4 Đợt Audit cũ (`docs/audits/`)** | 47 file trong `fullstack-integration/` (16), `independent-product-reality/` (14), `final-release-gate/` (8), `release-candidate-closure/` (9) |
| **C. Reports, Experiments & Evidence (TC2.7 / G7 & TC6)** | 14 file `docs/reports/`, 69 file `docs/experiments/` (`summary.md`, `exp_13..18`, `gate_effectiveness`, `personalization_audit`, `scheduled_eval_7d`), 68 ảnh PNG `docs/evidence/` |
| **D. Luận văn, Thuyết trình & Phản biện (TC4, TC3, TC5 / Mục 6)** | Tổng hợp `docs/`, `docs_ute/`, `artifacts/docx_output/`, `scripts/seed_evaluation_demo.py`, báo cáo Đợt 1–5 |

---

## 2. Kiểm toán TC2.6 (CI/CD & Vận hành — 5 điểm) & Gate G6

### 2.1. Đối chiếu 6 chặng Pipeline CI/CD bắt buộc (TC2.6 Mức 5)

Repo chỉ có **1 workflow duy nhất**: `.github/workflows/quality.yml` (114 dòng).

| # | Chặng Rubric TC2.6 Mức 5 | Trạng thái | Chi tiết thực tế (`path:line`) |
|---:|---|---|---|
| **1** | **Build** | ✅ **ĐẠT** | `uv sync`, `alembic upgrade head`, `ng build --configuration production` (`quality.yml:33–36,65–70`). |
| **2** | **Lint / Phân tích tĩnh** | ✅ **ĐẠT** | `ruff check/format`, `mypy --strict`, `lint-imports`, `ng lint`, `check-api-contract.sh` (`quality.yml:37,69–70`). |
| **3** | **Test** | ⚠️ **KHUYẾT & ĐANG ĐỎ** | Bỏ sót `tests/integration` (~162 BE tests dù CI đã dựng PG16+Redis!), E2E chạy 7/10 specs; tại `HEAD` đang **FAIL** cả BE branch-cov (`94.21% < 95%`) và FE Vitest (`5/936` fail). |
| **4** | **Quét bảo mật / phụ thuộc** | ❌ **THIẾU (0)** | **0** SAST (Bandit/Semgrep/CodeQL), **0** dependency audit (`pip-audit`/`pnpm audit`), **0** secret scan (`gitleaks`/`truffleHog`). |
| **5** | **Đóng gói Docker & Versioning** | ❌ **THIẾU (0)** | Job `e2e` chỉ chạy `docker compose up --build` (dev `Dockerfile.dev`) rồi `down`. Không build/push `Dockerfile.prod` lên registry (GHCR/DockerHub), **0** semantic release tag (`git tag -l` chỉ có 2 backup tag). |
| **6** | **Triển khai tự động (CD + Rollback)** | ❌ **THIẾU (0)** | **0** workflow deploy, **0** lần deploy tự động, **0** môi trường Staging/Production công khai có HTTPS, **0** rollback tự động. |

- **Tổng kết chặng:** **`3 / 6` chặng** (chỉ có CI cơ bản, **0 CD**).
- **Lịch sử CI (`gh run list`):** `gh` CLI chưa đăng nhập → cần mở trực tiếp GitHub Actions UI (`https://github.com/Coffat/FocusFlow/actions`) để xuất minh chứng tỉ lệ build xanh (`≥ 90%` cho Mức 5). Riêng số lần deploy tự động chắc chắn **`= 0`** và thời gian commit→staging = **N/A**.

### 2.2. Hạ tầng Vận hành, Monitoring/Alerting & 6 Lỗi Nội bộ Docker/Scripts (`CON-W6-01..04`, `BUG-W6-01..02`)
- **Môi trường công khai (tác động chéo sang TC2.2 & TC3):** **0 URL công khai**, 0 TLS/HTTPS (`docker-compose.prod.yml:223` chỉ bind `127.0.0.1:8080` HTTP; `.env.prod.example` toàn bộ placeholder `app.example.com`). Nếu bảo vệ chỉ chạy `localhost`, **TC2.2 bị chặn trần Mức 3** (`6,0–7,0/10`) và **TC3 không đạt Mức 5**.
- **Monitoring & Alerting:**
  - `/api/health` (`main.py:86–117,331–346`) kiểm tra sâu `SELECT 1` PG16 + `PING` Redis (rất tốt), nhưng thiếu kiểm tra Taskiq worker/scheduler & Outbox backlog.
  - **`structlog` JSON + PII redaction chỉ bật bán phần (`BUG-W6-01`):** `configure_logging()` chỉ gọi ở FastAPI `lifespan()` (`main.py:140`), **không gọi ở Taskiq worker/scheduler** và **không bridge Python stdlib `logging`** (trong khi `outbox/relay.py:20`, `execution_manager.py:41`, `job_store.py:24`, `config.py:16` dùng `logging.getLogger`) → log từ worker/stdlib bỏ qua JSON format và PII redaction!
  - **0** log tập trung (Loki/Sentry/ELK), **0** Metrics/APM (Prometheus/OTel/Grafana), **0** Alerting.
- **5 lỗi/mâu thuẫn kỹ thuật trong Docker & Scripts:**
  1. **`backend/Dockerfile:15–20` thiếu `COPY uv.lock`:** Dòng 20 chạy `uv sync --frozen ... || uv sync ...` → `--frozen` **luôn fail** và âm thầm cài đặt không khóa lockfile! Đồng thời backend prod chạy quyền **`root`** (`supervisord.prod.conf:3`) và image **không tự chứa** `supervisord.prod.conf` (phụ thuộc bind-mount host trong `docker-compose.prod.yml:102–104`).
  2. **`docker-compose.staging.yml` (8 dòng) xung đột cả dev lẫn prod:** Đặt `EMAIL_HOST=mailpit` — ghép với `prod` sẽ lỗi (không có `mailpit`), ghép với `dev` thì "staging" lại chạy `ng serve` + `uvicorn --reload` + mở port công khai + khóa Fernet hardcode.
  3. **`scripts/restore_postgres.sh:145,184` (`BUG-W6-02`):** Chế độ direct `DATABASE_URL` hoàn toàn **bỏ qua `DATABASE_URL`**, gọi `psql -U "$PGUSER"` (sẽ lỗi nếu không export riêng `PGHOST/PGPASSWORD`), không sanitize `TARGET_DB` khi nội suy SQL (`:157,168`), và default container/user/db lệch `docker-compose.prod.yml`. Không có backup tự động off-host.
  4. **`frontend/nginx.prod.conf:18–20,73`:** Thiếu security headers (`CSP`, `HSTS`, `Permissions-Policy`); `proxy_read_timeout 120s` nhỏ hơn trần Multi-Wave `300s` (`config.py:210`), lệch `600s` ở `nginx.conf:33`.
  5. **`scripts/grant_unlimited_quota.py` (115L):** Đã bị commit vào Git (chứa email cá nhân `hukhe23@gmail.com` ở `:101` + nối chuỗi SQL trực tiếp ở `:20–35`); lệch version `1.0.0` (`.env.example:11`) vs `2.0.0` (`pyproject.toml`, `package.json`); lệch `AI_DECOMPOSER_MAX_CONCURRENCY` (`6` vs `4`) và default `PAYMENT_PROVIDER="sepay"` (`config.py:267`).

> [!WARNING]
> **Đánh giá TC2.6 & Gate G6:** **AT RISK / SÁT NGƯỠNG G6** (pipeline hiện ĐỎ tại `HEAD`, `0` CD, `0` staging công khai, thiếu Hồ sơ STT 9).
> - **Tại `HEAD` hiện tại:** **Mức 2 (`2,0 – 2,5 / 5,0`)**.
> - **Sau khi sửa xanh 2 test CI nhưng chưa có CD/staging:** tối đa **Mức 3 (`2,75 – 3,0 / 5,0`)**.

---

## 3. Rà soát chéo 4 Đợt Audit cũ (`docs/audits/` — 47 Tệp) (`CON-W6-05`)

47 file ở 4 đợt audit cũ (`fullstack-integration`, `independent-product-reality`, `final-release-gate`, `release-candidate-closure`) chấm theo khung SaaS Readiness ở các commit cũ và hiện chứa **7 kết luận đã lỗi thời hoặc mâu thuẫn trực tiếp với thực tế `HEAD 8367d91`**:
1. **Tuyên bố sai "0 secrets / 0 leaks"** (`final-release-gate/01,08`, `release-candidate-closure/01,09`) ↔ Thực tế Wave 5 lộ `GOCSPX...gGei` vĩnh viễn trong git history (`a5e52820ee`) & Fernet key `hOS_br...fhU=` tại `docker-compose.yml:112`.
2. **Tuyên bố lỗi thời "ALL TESTS GREEN (1,061 BE + 666 FE + 37 E2E)"** ↔ Tại `HEAD`, 2 gate CI đang ĐỎ (FE fail 5/936, BE branch-cov `94.21% < 95%`).
3. **Tuyên bố lỗi thời "Alembic `0015`, 0 drift `schema.sql`"** ↔ Hiện đã lên `0018` (`0016` multi-gateway, `0017` milestone phase, `0018` `notification_preferences`), và `schema.sql` thiếu cột `0018`.
4. **Tuyên bố lỗi thời "0 live payment gateway / chỉ `local_mock`"** ↔ Hiện đã code đủ 3 adapter thật `PayOS/MoMo/VNPay` (nhưng vẫn mặc định `FREE_BETA`).
5. **Tuyên bố bị phá vỡ "Không track `scripts/grant_unlimited_quota.py` & `e2e_screenshots/*`"** ↔ Cả hai đều đã được commit vào Git.
6. **Tuyên bố thiếu chính xác về `restore_postgres.sh` & `Dockerfile` tái lập 100%** ↔ Thực tế có bug `DATABASE_URL` và thiếu `COPY uv.lock`.
7. **Hoàn toàn không cảnh báo các Gate `G1–G10` của Rubric CNPM v2** → tuyệt đối không dùng các phán quyết `READY / GO` của 4 đợt audit cũ thay cho đối chiếu Rubric môn học.

---

## 4. Kiểm toán TC2.7 (Thực nghiệm Người dùng — 5 điểm & Gate G7)

- **Thực chất 3 báo cáo `staging-uat-report.md`, `staging-uat-remediation-report.md`, `live-real-test-report.md`:** 100% kiểm thử kỹ thuật nội bộ của developer/Playwright trên Docker local với tài khoản tự động `uat.*@focusflow.vn` (được xác nhận rõ tại `ai-harness-validation-execution-report-2026-11-27.md:25` *"Human rating / learner study: Chưa thực hiện"* và `personalization_audit_report.md:20,128` *"KHÔNG CÓ DỮ LIỆU NGƯỜI DÙNG THẬT"*).
- **4 Metric TC2.7 hiện tại:**
  - Số người dùng thực: **`0`** | TSR thực đo: **N/A** | Điểm SUS: **N/A** | Vòng cải tiến trước–sau trên người dùng thật: **`0`**.
- **Trạng thái Gate G7:** **TRIGGERED (hiện tại Mức 1 `0 – 1,75 / 5,0`)** — phù hợp với xác nhận của nhóm ở Đợt 1 rằng **đang chuẩn bị triển khai khảo sát & thực nghiệm người dùng**.
- **Cảnh báo chống lỗi V4 (nghi làm giả/trình bày sai bản chất số liệu):**
  - Tuyệt đối không trích tiêu đề `"Staging UAT"`, `"5 Personas"`, `"5/5 (100%)"`, `"426 synthetic test users"`, `"Blind Review"` hay 68 ảnh PNG trong `docs/evidence/` như bằng chứng thực nghiệm người dùng thật!
  - Để đạt **Mức 5 TC2.7 (`4,5 – 5,0/5`)** trong đợt thực nghiệm sắp chạy: (1) deploy môi trường sạch (fix `PG-COLL-01` & ổn định LLM), (2) tuyển `≥ 12–15` người dùng thật (để chắc chắn `N ≥ 10` hoàn thành, gồm cả đối tượng ngoài lớp học), có danh sách ẩn danh + biên bản, (3) đo TSR 5–7 tác vụ cốt lõi (`≥ 90%`) + phiếu SUS Brooke 1996 chuẩn (`≥ 80`) có raw scores, (4) thực hiện **Vòng 1 (n=5–6) → commit sửa UX thật → Vòng 2 (đo lại so sánh Trước–Sau)**.

---

## 5. Kiểm toán TC6 (Kết quả Nổi bật — 5 điểm) & Kho Ảnh `docs/evidence/`

### 5.1. Điểm sáng khoa học thực sự mạnh cho TC6
Bộ thực nghiệm `docs/experiments/` (`exp_01..18`) & `docs/reports/` là tài sản nổi bật nhất của FocusFlow, ứng cử mạnh cho 2 tiêu chí của TC6 (*"Giải pháp kỹ thuật có tính mới"* & *"Kết quả thực nghiệm vượt xa metric cam kết"*):
- **Hybrid AI + Deterministic Scheduling (`exp_13` & `223` constraints):** `0.00%` hard constraint violation xuyên suốt `223/223` offline + `exp_15..18` live; loại bỏ 100% adjacent splits (`26 → 0`) & sensitive cross-day splits (`5 → 0`); Golden 18 E2E tăng `6.5x` (`11.1% → 72.2%`).
- **Evidence-driven Gate Ablation (`exp_15..17`):** Dùng cluster-bootstrap 95% CI chứng minh LLM Dual Critics/Arbiter/Judge tốn `+54%` chi phí nhưng chặn `0/54` lỗi → mạnh dạn gỡ khỏi hot path để giảm **`-42.9%` calls, `-60.7%` prompt tokens, `-27.2%` cost** mà vẫn giữ `0%` hard leak; sửa 6 bug tầng Memory đẩy Personalization trên tập unseen `0%` overlap (`exp_17`, 8/8 personas) lên **`+0.625*`** `overall`, **`+0.906*`** `preference_fit`, và Deterministic Pedagogy Linter tự sửa `5/5 (100%)` `WEAKNESS_NOT_COVERED`.
- **Milestone-Scoped Parallel Decomposer + 7-Dim SHA-256 Redis Checkpoint (`exp_14`, `exp_18`):** Vượt nút thắt `~138 tok/s` lên `309–512 tok/s` (`3.2x`), Hard 6 từ `0% → 83.3%`, lộ trình dài **16 milestones / 121 tasks** chạy trong **`46.44s`** (`0/121` lỗi cứng), resume checkpoint sau restart chỉ mất **`0.02–0.04s`** với `0` token lãng phí.

### 5.2. 4 Rủi ro Phương pháp luận & Mâu thuẫn Nội bộ PHẢI xử lý trước khi nộp TC6 (`RISK-W6-01..03`, `CON-W6-06`)

> [!CAUTION]
> **`RISK-W6-01` (CỰC KỲ NHẠY CẢM — Rủi ro Mục 6):** Toàn bộ `exp_01..18` & code chạy model tên **`gemini-3.8-flash-{low,medium,high}`** qua reverse-proxy cục bộ **`CobHub`/`CofHub` (`127.0.0.1:8045`)**, thậm chí `ai_cost_accounting_service.py:93–100` & `def17-ai-cost-accounting-final-report.md:7` khai báo *"Biểu giá Google Gemini 3.8 Flash Standard ($0.75/1M input, $3.75/1M output)"* — **không tồn tại model/bảng giá chính thức nào của Google có tên này**! Kèm theo `checkpoint_pr_breakdown.md:5` lộ `antigravity-proxy-key`, và ảnh `staging_uat_remediation_screenshots/04` hiển thị `"Gemini 3.8 Flash via SSE"`.
> - **Bắt buộc:** (1) Minh bạch bản chất proxy phát triển `CobHub` và model upstream thực sự; (2) Chạy **≥ 1 đợt đối chứng tái lập trên API chính thức công khai** (Google AI Studio / Gemini official model ID + biểu giá công khai có nguồn) để chứng minh kết quả độc lập & tái lập được.

- **Mâu thuẫn 2 biểu giá nội bộ (`CON-W6-06`):** `def17` / `ai_cost_accounting_service.py` tính **`$0.75 / $3.75`** per 1M tokens, trong khi `exp_15..18` tính **`$0.30 / $2.50`** (chênh `2.5x` input, `1.5x` output).
- **Lệch tuyến kiến trúc & dữ liệu báo cáo:** Các báo cáo 16–18/11 ca ngợi Dual Critics/Tier 3 Judge trong khi 27–28/11 đã gỡ bỏ (cần kể theo tiến hóa dựa trên dữ liệu, không trích lẫn); `ai-harness-validation-execution-report-2026-11-27.md` kết luận "chưa có thực nghiệm" đã bị lỗi thời bởi `exp_15..18`; `staging-uat` lệch mẫu số Step 3 (`2/6` vs `2/5`); `scheduled_eval_7d` có 16/17 lượt `hard_6 = 0%` (chạy cấu hình cũ) và 2 spike ngủ máy `334s`/`2,626s`.
- **Điểm yếu Blind Review & Link chết:** `blind-review-10-roadmaps.md` và `blind-review-hard-6-milestones.md` **để trống bảng điểm** (chấm 1 người bởi chính tác giả); `exp_15..17` dùng same-family LLM Judge; có 3 link chết tới `docs/plans/*` và 2 link trỏ thư mục cá nhân `/Users/vuthang/.gemini/antigravity/brain/.../scratch/...` (`live-real-test-report.md:78,102`).
- **Kho 68 ảnh `docs/evidence/`:** Bộ `staging_uat_remediation_screenshots/` (**9 PNG**) có giá trị cao nhất cho TC2.2/TC2.5/TC3 (nhưng cần lưu ý ảnh `04` có chữ `"Gemini 3.8 Flash"`); bộ `staging_uat_screenshots/` (**15 PNG**) chỉ dùng ghép cặp *Trước–Sau*; bộ `e2e_screenshots/` (**44 PNG**) bị lẫn phiên bản cũ/trùng prefix cần lọc lại; **0/68 ảnh** phục vụ được cho TC2.7.

---

## 6. Kiểm toán TC4 (Tiểu luận — 10 điểm), TC3 (Thuyết trình/Demo — 10 điểm) & Bộ 12 Câu hỏi Bẫy TC5/Mục 6 (15 điểm)

### 6.1. Hiện trạng TC4 (Tiểu luận chuyên ngành)
- **Bản thảo hoàn chỉnh (Chương 1 → Kết luận):** **0 file** (hiện chỉ có các tài liệu rời rạc và bản 3 chương Mục tiêu `FocusFlow_MucTieu_theo_mau_CLINIX.docx`). **Thiếu Hồ sơ STT 11** (Báo cáo kiểm tra đạo văn `≤ 20%`).
- **TLTK ngoại ngữ:** Có **10 nguồn học thuật/chuẩn quốc tế sạch** (đạt `≥ 5` cho Mức 5), nhưng còn **4 nguồn lỗi/ảo giác AI** (`RFC 5545`, `DOI Science 2019`, `Stack Overflow 73.7%`, `CHI 2005 23m15s`) + 12 URL `[E?]`, thiếu TLTK cho 3 mảng kỹ thuật lõi (Hexagonal/DDD/Outbox, RAG/RRF/OWASP LLM, Testing Effect/Metacognitive Calibration), và đang trộn lẫn chuẩn APA & IEEE.
- **Ước lượng TC4 hiện tại:** **Mức 1–2 (~3,5 / 10đ)** do chưa hợp nhất bản thảo & chưa có báo cáo đạo văn, nhưng nguyên liệu sẵn có rất dày để đạt Mức 4–5 khi tổng hợp & dọn lỗi.

### 6.2. Độ sẵn sàng TC3 (Thuyết trình & Demo trực tiếp)
- **Slide thuyết trình:** **0 file** | **Kịch bản Demo có timing (`±5%`):** **0 file** | **URL triển khai công khai:** **0** | **Visual CI/Coverage/UAT:** chưa sẵn sàng (`ai-eval-v2.json` = 0 bytes, 0 FE coverage, 0 UAT thật).
- **Công cụ dữ liệu demo (`scripts/seed_evaluation_demo.py`, 1.117 dòng):** Seed tốt 3 luồng Evaluation (Takeaway Debt, Prove Mode + Illusion of Competence, Weekly Review), **nhưng còn 2 lỗ hổng cần vá (`BUG-W6-03`):** (1) **Bug ngày Thứ Hai (`L345–353`)**: nếu chạy vào Thứ Hai sẽ dồn 4 task & 3 phiên tuần này vào cùng ngày Chủ nhật; (2) **Thiếu seed 5 phân hệ lõi** (`weekly_availabilities`, `knowledge_sources`, `notifications`, `calendar_connections`, `payment_transactions` & tài khoản `ADMIN`) và hardcode `gemini-3.8-flash-high` (`L1010`).

### 6.3. Bộ 12 Câu hỏi Bẫy Phản biện & Kiểm tra Đạo văn Mục 6 (TC5 — 15 điểm & V0–V4)
*(6 câu mã nguồn/kỹ thuật + 6 câu tài liệu/số liệu — rủi ro trực tiếp V1–V4 nếu trả lời sai trong 3 phút/câu)*

1. **`BUG-W4-01` Google Calendar Self-Blocking (`handle_google_calendar_oauth_callback_use_case.py:142–158`):** Tại sao thêm chính lịch `"FocusFlow"` vào `source_calendars_json` để `freeBusy` tự chặn lịch rảnh? → *Sửa trước bảo vệ.*
2. **`BUG-W4-02` & `BUG-W4-03` Overdue UTC vs ICT & Abandoned Sweeper (`execution/presentation/tasks.py:124–131,165,178`):** Tại sao cron 00:05 ICT lại tính ngày theo UTC (trễ 1 ngày) và Abandoned Sweeper bỏ quên `schedule_blocks`? → *Sửa trước bảo vệ & nắm chắc tách biệt `tasks` ↔ `schedule_blocks`.*
3. **Dead param Schedule Resilience & Tier 3 Judge tắt mặc định (`spatio_temporal_engine.py:3367`, `config.py:224`):** Tại sao tài liệu nhấn mạnh `buffer_minutes_per_week` & Tier 3 Judge nhưng code bỏ qua/tắt cứng? → *Giải trình bằng dữ liệu Gate Ablation `exp_15` (`0/54` lỗi, tiết kiệm `-27%` cost) & đồng bộ lại SRS.*
4. **Overdue Recovery deterministic (`proposal_management_use_cases.py:2653–2705`):** Tại sao tạo `reservation_id` giả, 0 LLM, 0 quota, không trừ budget trái SRS `FR-ADAPT-002`? → *Giải trình tách AI Reasoning vs Deterministic Engine & cập nhật SRS.*
5. **Lộ `GOCSPX...` (`a5e52820ee`) & Fernet key (`docker-compose.yml:112`) trái tuyên bố "0 secrets":** Đã thu hồi/scrub chưa? → *Rotate, scrub git history, thêm `gitleaks`, ghi vào AI Usage Log.*
6. **File `.agents/rules/rule.md` nhắc `EmotionService` / `@Input()/@Output()`:** Có copy từ dự án khác không (nguy cơ V4)? → *Xóa sạch trước khi nộp.*
7. **4 lỗi ảo giác trích dẫn (`RFC 5545 Deshpande`, `DOI aau7958`, `Stack Overflow 73,7%`, `CHI 2005 23m15s`):** Yêu cầu tóm tắt nguồn gốc → *Sửa sạch trước nộp & đưa chính vụ bắt lỗi này vào AI Usage Log (TC2.3 Mức 5).*
8. **Lỗi mật mã `Fernet = AES-256-GCM` (`ADR-008:52`) & Calendar sai BC (`execution` vs `account`):** Giải thích thuật toán thật (`AES-128-CBC + HMAC-SHA256`) & cập nhật ADR/C4.
9. **Lệch cột `milestone_proofs` / `learner_concept_masteries` / `payment_transactions` & `PasswordResetToken` (Redis vs DB):** Cập nhật Data Dictionary/Class Diagram & giải trình thiết kế ephemeral Redis TTL.
10. **Model `gemini-3.8-flash` & proxy `CobHub` (`127.0.0.1:8045`) + lệch 2 biểu giá (`$0.75/$3.75` vs `$0.30/$2.50`):** Giải trình minh bạch & chạy 1 đợt đối chứng trực tiếp API chính thức công khai.
11. **Chênh lệch commit (`94,9%` Thắng vs `5,1%` Duẩn) + `0` AI Usage Log (Gate G3) + `Góc nhìn Cố vấn` / link `../../brain/`:** Lập `docs/ai-usage-log.md`, dọn dấu vết AI thô, cả 2 SV cùng luyện tự giải trình mọi module mình phụ trách.
12. **5 tính năng SRS chưa code (GDPR Delete, AI Micro-Stepping, Reset Ritual, What-if, Admin UC-26) & 3 câu SQL KPI lỗi schema (`business-goals-and-kpis.md:120,286,294`):** Sửa 3 SQL chạy xanh trên PG16 và chốt rõ phạm vi MVP bàn giao vs tính năng feature-gated.

---

## 7. Tổng hợp Thiếu hụt Rubric Đợt 6 (`GAP-W6-*`)

| Mã Gap | Mức ưu tiên | Tiêu chí / Gate | Mô tả ngắn gọn |
|---|---|---|---|
| **GAP-W6-01** | **P0 (Blocker)** | **TC2.7 & Gate G7** | `0` người dùng thật, chưa có TSR/SUS/vòng cải tiến trước–sau (đang chuẩn bị thực hiện). |
| **GAP-W6-02** | **P0 (Blocker)** | **TC2.6 (G6), TC2.2 & TC3** | Chỉ đạt `3/6` chặng CI (đang ĐỎ tại `HEAD`), `0` Security/Deps Scan, `0` Docker Prod Packaging/Registry, `0` CD, `0` Staging/Production URL công khai có HTTPS, `0` Log tập trung/Alerting. |
| **GAP-W6-03** | **P0 (Blocker)** | **TC4 & Hồ sơ STT 11** | Chưa có bản thảo Tiểu luận chuyên ngành hoàn chỉnh (Chương 1 → Kết luận) và chưa có Báo cáo kiểm tra trùng lặp/đạo văn (`≤ 20%`). |
| **GAP-W6-04** | **P0 (Blocker)** | **TC6 & Mục 6** | Rủi ro cực nhạy cảm về model `gemini-3.8-flash` / proxy `CobHub` (`127.0.0.1:8045`) + biểu giá không tồn tại công khai & lệch 2 biểu giá (`$0.75/$3.75` vs `$0.30/$2.50`). |
| **GAP-W6-05** | **P1 (High)** | **TC3 & Ops Hygiene** | `0` Slide, `0` Demo Script, bug ngày Thứ Hai + thiếu seed 5 phân hệ ở `seed_evaluation_demo.py`; `backend/Dockerfile` thiếu `COPY uv.lock`/non-root/`supervisord.prod.conf`; `restore_postgres.sh` bug `DATABASE_URL`; `structlog` không phủ worker/stdlib; `grant_unlimited_quota.py` commit lộ email cá nhân. |

---

## 8. Wave Gate 6 — Xác nhận trước khi sang Đợt 7 (Đợt cuối cùng)

Đợt 6 đã hoàn tất rà soát 100% phần còn lại của kho lưu trữ. Ở **Đợt 7 (Wave 7 — Tổng hợp Chéo, Phiếu Tự chấm Rubric v2 & Lộ trình Khắc phục Ưu tiên)**, tôi sẽ hợp nhất toàn bộ phát hiện từ 6 đợt vào báo cáo tổng tại `docs/audits/rubric-v2-consistency/00-master-audit-and-rubric-scorecard.md`:
1. Executive Summary & Bản đồ Mâu thuẫn Toàn hệ thống (gom nhóm, chống trùng, phân loại mức độ nghiêm trọng).
2. Bảng Trạng thái 10 Quy tắc Chặn điểm (`G1–G10`) & Rủi ro Đạo văn (`V0–V4`).
3. **Phiếu Tự chấm Điểm Rubric v2 đầy đủ 100 điểm (Mục 5 & Mục 9)** — hiển thị điểm ước lượng **trước & sau Gate**, kèm **Gap lên Mức 4** và **Gap lên Mức 5** cho từng tiêu chí.
4. Checklist **12 Hồ sơ Minh chứng Bắt buộc (Mục 8 Rubric)**.
5. **Lộ trình Khắc phục Phân tầng Ưu tiên (`P0` Gỡ Gate & Sửa Lỗi Cốt lõi → `P1` Đẩy điểm Mức 4–5 ROI cao → `P2` Hoàn thiện Tiểu luận & Bảo vệ)** chia thành từng gói việc rõ ràng để bạn dễ duyệt sửa sau này.
