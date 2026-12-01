# Báo cáo Kiểm toán Đợt 5 (Wave 5): Kiểm chứng Thực thi Chất lượng Mã nguồn, Kiểm thử, Bảo mật & Git Governance (TC2.3, TC2.4, TC2.5)

> **Ngày kiểm toán:** 2026-12-01  
> **Nhánh / Commit:** `feat/email-templates` (`HEAD 8367d91`, `214` commits; `main` `209` commits; `--all` `253` commits)  
> **Chế độ:** Audit-only (chạy trực tiếp các lệnh read-only; toàn bộ build/coverage xuất `/tmp/` rồi xóa sạch; `git status` không thay đổi bất kỳ file gốc nào; mọi giá trị nhạy cảm đều được che mờ `prefix...suffix`)  
> **Khung đối chiếu:** `docs/Rubric_Do_An_Mon_Hoc_CNPM_v2.docx.md` (TC2.3 [G3, G4], TC2.4 [G8, lint, static analysis, duplication, Git/PR, secret scan], TC2.5 [G5, Test Plan, ≥ 4 tầng test, coverage ≥ 70%, 100% pass, defect tracker])

---

## 1. Bảng Kết quả Đo lường Thực tế Toàn bộ Cổng Chất lượng (Live Read-Only Run)

| Cổng kiểm tra | Lệnh thực thi | Exit | Kết quả đo thực tế | So với Rubric Mức 5 |
|---|---|---:|---|---|
| **BE Ruff Lint** | `backend/.venv/bin/ruff check .` | `0` | **0 lỗi** (`0.09s`, `0.00` lỗi/1k SLOC) | ✅ **ĐẠT** (`0` lỗi) |
| **BE Ruff Format** | `backend/.venv/bin/ruff format --check .` | `0` | **0 lỗi** (`530 files already formatted`, `0.05s`) | ✅ **ĐẠT** |
| **BE Mypy Strict** | `backend/.venv/bin/mypy --strict src` | `0` | **0 issues** trên `352` source files (`16.50s`) | ✅ **ĐẠT** (`0` Blocker/Critical) |
| **BE Import-Linter** | `backend/.venv/bin/lint-imports` | `0` | **5/5 contracts kept, 0 broken** (`342` files, `1,210` deps) | ✅ **ĐẠT** |
| **BE Unit + AI Evals + Line Cov** | `pytest tests/unit tests/ai_evals --cov=src` *(mock)* | `0` | **`1,180 passed, 1 skipped` (100% thực thi, `88.04s`)**; **Line coverage tổng `76.68%`** (`domain 91.62%`, `application 82.64%`, `harness 84.99%`, `public_api 86.57%`) | ✅ **ĐẠT** (`≥ 70%` lõi & `100%` pass) |
| **BE CI Branch-Cov Gate (`95%`)** | `pytest ... --cov-branch --cov-fail-under=95` (3 core modules) | **`1`** | **FAIL: `94.21% < 95%`** (`spatio_temporal_engine` `94%`, `execution/public_api` `92%`, `hybrid_availability` `99%`) | ❌ **ĐỎ NGAY TẠI `HEAD`** (thiếu `0.79%`) |
| **API Contract Sync** | `bash scripts/check-api-contract.sh` | `0` | **0 diff** (`openapi-typescript 7.13.0`, khớp `0018` `NotificationPreferencesDTO`) | ✅ **ĐẠT** |
| **FE Angular Lint** | `cd frontend && pnpm exec ng lint` | `0` | **0 lỗi, 0 cảnh báo** (`0.00` lỗi/1k SLOC) | ✅ **ĐẠT** (`0` lỗi) |
| **FE Unit Tests (Vitest)** | `cd frontend && pnpm exec ng test --watch=false` | **`1`** | **FAIL: `5 failed \| 931 passed (936)` (`99.47%`)** trên 3 file public (`faq`, `features`, `how-it-works` do `@defer (on viewport)`) | ❌ **CHƯA ĐẠT `100%` pass** |
| **FE Coverage Provider** | Kiểm tra `package.json` & `angular.json` | — | **Chưa cài `@vitest/coverage-v8` / `istanbul`** → **0 báo cáo coverage FE** | ❌ **THIẾU MINH CHỨNG FE** |
| **FE Production Build** | `ng build --configuration production --output-path /tmp/ff-fe-dist` | `0` | **PASS (`8.69s`)**, `initial` = **`1.01 MB`** (**1 warning** vượt budget `1.00 MB` thêm `12.48 kB`) + 1 Sass `@import` deprecation warning | ⚠️ **PASS có 2 cảnh báo** |

---

## 2. Phân rã Độ phủ & Chỉ số Bảo trì Mã nguồn (TC2.4 & TC2.5)

### 2.1. Độ phủ dòng lệnh Backend (`backend/src/` — 352 files, 34,875 statements)
- **Tổng `backend/src/`:** **`76.68%`** (`26,742 / 34,875`).
- **Theo Bounded Context:** `planning` **`82.81%`** | `evaluation` **`82.14%`** | `shared_kernel` **`80.23%`** | `root (main.py)` **`76.28%`** | `execution` **`69.99%`** | `account` **`62.41%`**.
- **Theo tầng kiến trúc:** `domain` **`91.62%`** (`domain/services 92.44%`, `domain/models 88.89%`) | `public_api` **`86.57%`** | `shared_kernel/application/harness` **`84.99%`** | `application` **`82.64%`** | `infrastructure` **`63.14%`** | `presentation` **`61.09%`**.
- **Ghi nhận tích cực:** Mô-đun cốt lõi (`domain` + `application` + `harness`) đạt **`82%–92%`**, vượt xa ngưỡng `≥ 70%` của TC2.5 Mức 5. Các file phủ thấp (`google_calendar_adapter 11.4%`, `billing.py 18.3%`, `billing_router 20.8%`, `outbox/relay 24.4%`) chủ yếu thuộc tầng hạ tầng/integration (vốn có 40 file `tests/integration` nhưng chưa được chạy trong gate CI).

### 2.2. Kích thước, God Files & Tỉ lệ Mã trùng lặp (`duplication %` — TC2.4 Mức 5 yêu cầu `≤ 3%`)

| Phần mềm | SLOC (prod viết tay) | File > 1,000 dòng | Top 3 God Files dài nhất | Duplication (window 6–8 dòng chuẩn hóa) | So với TC2.4 (`≤ 3%`) |
|---|---:|---:|---|---|---|
| **Backend (`backend/src/`)** | `82,511` (`75,272` AST-clean) | **19 files** | `spatio_temporal_engine.py` (`4,336`L), `milestone_scoped_decomposer.py` (`3,855`L), `proposal_management_use_cases.py` (`2,715`L) | **`10.87% – 16.24%`** tổng (`4.24% – 6.88%` xuyên file; `2.93%` xuyên file ở w=10) | ❌ **CHƯA ĐẠT `≤ 3%`** |
| **Frontend (`frontend/src/app/`, trừ `schema.d.ts`)** | `65,173` (`71,851` gồm `schema.d.ts`) | **10 files** | `roadmap.service.ts` (`2,529`L), `roadmap-page.component.html` (`2,218`L), `settings-page.component.ts` (`2,197`L) | **`6.62% – 10.65%`** tổng (`2.93% – 5.31%` xuyên file) | ❌ **CHƯA ĐẠT `≤ 3%`** |

*(Ghi chú kỹ thuật: Phép đo rolling-window là ước lượng nội bộ thay thế khi chưa chạy SonarQube/jscpd chính thức; nguồn trùng lặp BE chủ yếu ở ORM boilerplate `created_at/updated_at` & telemetry signature, FE ở `error-state`, `milestone-approval-dialog`, `workspace-left-panel`, `roadmap.service`.)*

---

## 3. Quét Secret Toàn diện — Working Tree (`HEAD`) & Toàn bộ 253 Commits Git (`CON-W5-01`, `RISK-W5-01`)

> [!CAUTION]
> **KẾT QUẢ TC2.4 (`0 secret lộ`): FAIL — MÂU THUẪN TRỰC TIẾP VỚI BÁO CÁO AUDIT CŨ!**  
> Hai báo cáo `docs/audits/final-release-gate/08-final-go-no-go-assessment.md` và `docs/audits/release-candidate-closure/09-final-release-candidate-verdict.md` đều tuyên bố **"0 secrets rò rỉ"**, nhưng kiểm toán toàn bộ 253 commits + `HEAD` phát hiện **1 Real Google OAuth Client Secret đã lộ trong lịch sử Git** và **1 khóa mã hóa Fernet 32-byte hợp lệ đang hardcode tại `HEAD`**!

| # | Commit / Trạng thái | File : Dòng | Biến | Giá trị (che mờ) | Phân loại | Rủi ro & Hành động bắt buộc |
|---:|---|---|---|---|---|---|
| **1** | `a5e52820ee` (`2026-11-11`, `Dinh-Duan`; còn vĩnh viễn trong `main`, `origin/main`, `HEAD` & 28+ nhánh; xóa ở working tree tại `a24c2f388b`) | `docker-compose.yml` (lịch sử Git) | `GOOGLE_CLIENT_SECRET` | `GOCSPX...gGei` | **REAL SECRET** | **CRITICAL:** Phải **thu hồi/rotate ngay** trên Google Cloud Console và **scrub lịch sử Git** (`git filter-repo` / BFG) trước khi cấp quyền repo cho Hội đồng! |
| **2** | `a5e52820ee` → **CÒN NGUYÊN TẠI `HEAD`** | `docker-compose.yml:112` | `CALENDAR_ENCRYPTION_KEY` | `hOS_br...fhU=` *(valid 32-byte Fernet key)* | **REAL KEY / HARDCODED DEFAULT** | **HIGH:** Khóa Fernet thật bị đặt làm fallback mặc định; nếu chạy compose quên set env sẽ mã hóa OAuth tokens bằng khóa công khai này. |
| **3** | `a5e52820ee` → `HEAD` | `docker-compose.yml:113` & `frontend/src/app/constant/api.constant.ts:18` | `GOOGLE_CLIENT_ID` | `227549....com` | **Public ID** | **LOW / Lệch cấu hình:** Không phải secret theo chuẩn OAuth 2.0, nhưng **lệch Google Cloud Project ID** so với mục #4! |
| **4** | `f77a36af26` → `HEAD` | `backend/src/shared_kernel/config.py:150–152` | `google_client_id` | `408847....com` | **Public ID** | **LOW / Mismatch:** Khác ID `227549...` ở compose/FE → dễ gây lỗi `aud` mismatch khi chạy BE local ngoài compose. |
| **5** | `HEAD` & History | `.env`, `backend/.env`, `.env.prod.example` | File `.env` thật, AWS/AIza/ghp/sk/PEM/PayOS/MoMo/VNPay | `0` kết quả | **SAFE** | `.env` và `backend/.env` được `.gitignore`, **0 lần** bị commit; `.env.prod.example` sạch 100%; `config.py:411` chặn cứng `_DEFAULT_SECRET_KEY` ở production. |

- **Khoảng trống CI (TC2.4 & TC2.6):** `.github/workflows/quality.yml` **chưa có công cụ quét secret tự động (`gitleaks` / `truffleHog`)** → không có báo cáo quét secret để nộp cho Hồ sơ STT 7 (Rubric Mục 8).

---

## 4. Phân tích Git History, Pull Request Governance & Gate G8 (TC2.4)

| Metric Git / PR (Rubric Mục 5) | Ngưỡng Mức 5 | Kết quả đo thực tế | Đánh giá |
|---|---:|---|---|
| **Tỉ lệ tuần có commit trong kỳ đồ án** | `≥ 90%` | • Tính từ đầu kỳ WBS (`28/08 → 30/11`, 14 tuần): **`9/14` (`64.3%`)** (trống W01–W04 & W06).<br>• Tính từ ngày tạo repo (`29/09 → 30/11`): **`8/9` (`88.9%`)** theo block 7 ngày hoặc **`9/10` (`90.0%`)** theo ISO week (chỉ trống W41 `05/10–11/10`).<br>• **Cảnh báo dồn cục:** `114/214` commits (`53.3%`) dồn vào 2 tuần W11–W12 (`81` commits riêng tuần `10–16/11`). | ⚠️ **Mức 3 (nếu tính theo kỳ WBS) / Mức 4–5 (nếu tính từ ngày lập repo)** |
| **Phân bổ đóng góp theo thành viên** | Cân đối theo phân công | • **Vũ Thắng** (`CoffatDev` + `CoffatDev(ThangVu)`): **`203 / 214` commits (`94.9%`)**, `+629,351 / -68,393` lines (`29/09 → 30/11`).<br>• **Phan Đình Duẩn** (`Dinh-Duan`): **`11 / 214` commits (`5.1%`)**, `+100,985 / -8,110` lines (chỉ hoạt động `20/10 → 12/11`, 24 ngày). | 🔴 **RỦI RO LỚN KHI BẢO VỆ** — dễ bị hội đồng chất vấn đóng góp của thành viên 2 |
| **Chất lượng Commit Message** | Có ý nghĩa | **`195/195` (`100.0%`)** non-merge commits đúng chuẩn Conventional Commits (`feat/fix/docs/refactor/test/chore`). | ✅ **Xuất sắc** |
| **Tỉ lệ thay đổi đi qua PR có review** | `≥ 90%` | `gh` CLI chưa đăng nhập nên không đọc được GitHub approval API; tuy nhiên lịch sử `--first-parent` trên `main` cho thấy: **`31/41` (`75.6%`) sự kiện đẩy thẳng lên `main` không qua PR** (`156/209 = 74.6%` commits đi qua 7 PR merges `#1, #3, #4, #5, #6, #7, #11`), và **8/8 PR merges đều do chính `CoffatDev` bấm merge** (6/8 PR chỉ chứa commit của riêng `CoffatDev` — không có peer review chéo!). | ❌ **KHÔNG ĐẠT Mức 5** (~Mức 3) |
| **Gate G8 — Quyền truy cập repo & Build được** | Cấp quyền hội đồng + Build được | Remote: `https://github.com/Coffat/FocusFlow.git` (chưa xác minh `PUBLIC/PRIVATE` do `gh` chưa auth). FE production build xanh (`exit 0`), BE static xanh (`exit 0`), nhưng FE unit test & BE branch-cov gate đang đỏ (`exit 1`). **Tuyệt đối không mở PUBLIC trước khi rotate & scrub `GOCSPX...gGei`!** | ⚠️ **AT RISK** |

---

## 5. Kiểm toán TC2.3 — Làm chủ và Kiểm soát AI (Gates G3 & G4)

> [!CAUTION]
> **TRẠNG THÁI GATE G3: TRIGGERED (HIỆN ĐANG BỊ CHẶN TRẦN ĐIỂM `≤ 2,75 / 5`)!**
> - **Nhật ký sử dụng AI (AI Usage Log):** **0 file** trong toàn repo (`ai_usage_logs` chỉ là bảng DB telemetry của sản phẩm).
> - **Bản cam kết không sử dụng AI:** **0 file** — VÀ **TUYỆT ĐỐI KHÔNG ĐƯỢC CHỌN PHƯƠNG ÁN NÀY!**
> - **Lý do chống chỉ định Gate G4 (0 điểm + xử lý đạo văn Mục 6):** Repo có **4 nhóm bằng chứng dùng AI công khai không thể chối cãi**:
>   1. **102 files** cấu hình AI agent (`AGENTS.md`, `.agents/{rules,skills,workflows,mcp_config*}`, `.specify/*`).
>   2. **4.268 dòng** bản ghi hội thoại AI nguyên văn tại `docs/research/research-discovery-phu-luc-hoi-thoai.md`.
>   3. **71 file** báo cáo/audit trong `docs/reports/` & `docs/audits/` do agent đồng tác giả.
>   4. **3 nhánh Git local** mang tiền tố `codex/*` (`codex/dynamic-milestone-subjobs`, `codex/harness-engineering`, `codex/roadmap-generation-v13`).

- **Lợi thế sẵn có để biến TC2.3 từ Gate G3 thành Mức 5 (`4,5 – 5,0 / 5đ`):** Nhóm có sẵn kho bằng chứng thực chiến vượt xa yêu cầu `≥ 5` lỗi/ảo giác AI tự phát hiện & sửa (7 sai nhận định audit đã đối soát tại `docs/audits/fullstack-integration/09-audit-reconciliation.md`, 34 findings tại `06-independent-findings-registry.md`, 13 BUG tại `staging-uat-report.md`, cộng chính các lỗi ảo giác AI mà chiến dịch rà soát này vừa phát hiện như `RFC 5545`, `DOI Science`, `Fernet AES-256-GCM`, và báo cáo audit tuyên bố "0 secrets" sót `GOCSPX...`!). Chỉ cần hệ thống hóa thành 1 file `docs/ai-usage-log.md` đối chiếu trực tiếp với commit hash + quy trình kiểm soát đầu ra AI.

---

## 6. Kiểm toán TC2.5 — Kiểm thử Phần mềm & Quản lý Defect (Gate G5)

### 6.1. Kiểm kê các tầng kiểm thử đã triển khai (`1,922+` tests tự động)

| Tầng kiểm thử | Quy mô trong mã nguồn | Trạng thái chạy trong CI (`quality.yml`) | Đánh giá TC2.5 |
|---|---:|---|---|
| **1. Unit — Backend (Pytest)** | `93` files, `752` hàm (`1,180` items thực thi) | ✅ Có (`backend-tests`) — **100% pass**, line cov **`76.68%`**, nhưng **branch-cov gate 95% đang FAIL (`94.21%`)** | Mạnh, cần vá 0.79% branch cov |
| **2. Unit — Frontend (Vitest)** | `123` files, `936` cases | ✅ Có (`frontend-static`) — **hiện FAIL 5/936** (`faq`, `features`, `how-it-works` `@defer`), **chưa có coverage report** | Cần sửa 5 test + cài coverage |
| **3. Integration / API (Backend)** | `40` files, `147` hàm (+ `4` root / `10` + `2` eval / `5` = **`162` tests**) | ❌ **KHÔNG chạy trong CI** (dù CI đã dựng sẵn PG16 + Redis + chạy Alembic!) | **Lỗ hổng CI lớn** |
| **4. E2E / UI (Playwright)** | `10` files, `37` cases (`68` ảnh `docs/evidence/`) | ⚠️ Chạy **`7/10` files** (bỏ `e2e_full_workflow`, `p2b2a`, `signal_e2e_evidence`) | Tốt |
| **5. AI Eval & Property-based** | `5` files (`35` hàm: `223` constraints + `120` workflows v2) + `2` property files | ✅ Có (offline mock) | **Điểm mạnh vượt trội** |
| **6. Security Testing** | `11` security test files + `13/13` live 2-user gate | ⚠️ Chỉ chạy phần nằm ở `tests/unit` (bỏ 3 integration files & `p3_independent_sec_gate.py`) | Khá mạnh |
| **7. Performance / Load Testing** | **0** script chuẩn (k6/Locust) trong repo (chỉ có kết quả burst ad-hoc trong báo cáo RC) | ❌ KHÔNG | Thiếu bộ tái lập |
| **8. Accessibility (A11y / Lighthouse)** | **0** test tự động (`axe-core` / Lighthouse CI) & **0** báo cáo đo Lighthouse | ❌ KHÔNG | **Vi phạm cam kết `AGENTS.md` (Lighthouse ≥ 90)** |

### 6.2. 3 Khoảng trống hồ sơ chặn TC2.5 Mức 5 (Gate G5 PASS vì có 1,922+ automated tests)
1. **Thiếu Master Test Plan tổng thể:** `docs/testing/` chỉ có duy nhất `FR-AVAIL-TEST-GUIDE.md` (cho riêng 1 phân hệ `FR-AVAIL`, bám `SRS v1.2` cũ); `docs/engineering/harness-quality.md` chỉ dài 20 dòng.
2. **Thiếu Ma trận truy vết `Test Case ↔ Acceptance Criteria (SRS FR/UC)`:** Toàn bộ RTM hiện có chỉ nối tới DB/ADR, chưa nối xuống mã `TC-*` / file test cụ thể (yêu cầu trực tiếp của TC2.5 Mức 5).
3. **Thiếu Bug Tracker tập trung với vòng đời lỗi:** Không dùng GitHub Issues (0 tham chiếu `Fixes #N` trong 214 commits); các defect nằm phân mảnh ở 4 nơi (`13` BUG trong `staging-uat-report.md`, `39` findings ở `fullstack-integration`, `34` ở `independent-product-reality`, `23` ở `srs-uml-audit-report.md`).

---

## 7. Danh mục Phát hiện & Thiếu hụt Rubric Đợt 5 (`CON-W5-*`, `GAP-W5-*`, `RISK-W5-*`)

| Mã | Mức ưu tiên | Tiêu chí / Gate | Mô tả ngắn gọn |
|---|---|---|---|
| **GAP-W5-01 / RISK-W5-01** | **P0 (Blocker)** | **TC2.4 (`0 secrets`) & Gate G8** | Lộ **Real Google OAuth Client Secret (`GOCSPX...gGei`)** trong lịch sử Git (`a5e52820ee` → `main`/`HEAD`) và hardcode **valid 32-byte Fernet key** (`hOS_br...fhU=`) tại `docker-compose.yml:112`; mâu thuẫn với 2 báo cáo audit cũ tuyên bố "0 secrets"; thiếu `gitleaks` trong CI. |
| **GAP-W5-02** | **P0 (Blocker)** | **TC2.3 & Gate G3/G4** | **0 AI Usage Log** (kích hoạt Gate G3 chặn trần `≤ 2.75/5`); repo có 102 file agent + 4.268 dòng log AI + 3 nhánh `codex/*` nên bắt buộc lập AI Usage Log + ≥ 5 lỗi AI tự sửa (tuyệt đối không nộp cam kết không dùng AI). |
| **GAP-W5-03** | **P0 (Blocker)** | **TC2.5 (`100% pass`)** | Ngay tại `HEAD` (`feat/email-templates`) có **2 cổng test đang ĐỎ**: (1) FE Vitest FAIL **5/936** tests trên `faq`/`features`/`how-it-works` (`@defer`); (2) BE CI branch-coverage gate FAIL **`94.21% < 95%`**. |
| **GAP-W5-04** | **P1 (High)** | **TC2.5 (Test Plan, Integration CI, FE Cov, A11y, Defect Tracker)** | Thiếu Master Test Plan tổng thể, thiếu ma trận `TC ↔ AC`, thiếu coverage report FE (`@vitest/coverage-v8`), CI bỏ sót **162 BE tests** (`tests/integration` + `evaluation` + root) & 3/10 E2E specs, 0 kiểm thử Lighthouse/A11y tự động, Defect Log phân mảnh. |
| **GAP-W5-05** | **P1 (High)** | **TC2.4 (Git/PR & Duplication)** | Mất cân bằng commit cực lớn (**94.9% Thắng vs 5.1% Duẩn**); `75.6%` thay đổi trên `main` không qua PR & thiếu peer-review chéo; weekly coverage `64.3%` từ đầu kỳ WBS (`88.9%` từ ngày tạo repo); duplication ước `6.62%–16.24%` (vượt `≤ 3%`), `29` file prod > 1,000 dòng; FE initial bundle `1.01 MB` vượt warning budget `1.00 MB`. |
| **CON-W5-01** | **P2 (Medium)** | **Config Consistency** | `GOOGLE_CLIENT_ID` lệch giữa `docker-compose.yml:113`/`api.constant.ts:18` (`227549...`) và `backend/src/shared_kernel/config.py:150` (`408847...`). |

---

## 8. Wave Gate 5 — Xác nhận trước khi sang Đợt 6

Đợt 5 đã hoàn tất toàn bộ đo lường thực tế (read-only) cho TC2.3, TC2.4 và TC2.5. Ở **Đợt 6 (CI/CD, Vận hành, Thực nghiệm Người dùng, Luận văn & Hồ sơ Minh chứng — TC2.6, TC2.7, TC4, TC6 & Sẵn sàng TC3/TC5)**, kế hoạch sẽ kiểm toán:
- `.github/workflows/quality.yml`, 4 file `docker-compose*.yml`, `Dockerfile*`, `supervisord*.conf`, `nginx*.conf`, `scripts/*` đối chiếu **6 chặng CI/CD & Gate G6 (TC2.6)**.
- Toàn bộ 4 đợt audit cũ trong `docs/audits/` (47 file), 14 `docs/reports/`, 69 `docs/experiments/` & 68 ảnh `docs/evidence/` đối chiếu **TC2.7 (UAT người dùng thật — Gate G7)**, **TC6 (Kết quả nổi bật)** và **TC4 (Luận văn & TLTK)**.
- Độ sẵn sàng **TC3 (Thuyết trình/Demo)** và danh mục **10–15 câu hỏi bẫy phản biện / kiểm tra đạo văn Mục 6 (TC5)** rút trực tiếp từ các điểm nóng kỹ thuật & mâu thuẫn đã phát hiện.
