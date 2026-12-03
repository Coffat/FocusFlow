# Báo cáo Kiểm chứng Độc lập (Senior Audit Review) & Giải pháp Khắc phục Toàn diện theo Rubric CNPM v2

> **Ngày kiểm chứng:** 2026-12-01  
> **Vai trò thực hiện:** Senior Principal Software Engineer & Lead Rubric Auditor  
> **Đối tượng kiểm chứng:** Bộ 07 báo cáo kiểm toán trong `docs/audits/rubric-v2-consistency/` (`00` đến `06`)  
> **Nhánh / Commit đối chứng thực tế:** `feat/email-templates` (`HEAD 8367d916d6814307b6d10988054133f725511252` — `214` commits trên `HEAD`, `209` trên `main`, `253` trên `--all`)  
> **Chuẩn tham chiếu gốc:** Rubric Chấm điểm Đồ án Môn học — Khoa CNTT, Ngành Công nghệ Phần mềm, HCMUTE ([Rubric_Do_An_Mon_Hoc_CNPM_v2.docx.md](../../Rubric_Do_An_Mon_Hoc_CNPM_v2.docx.md))  
> **Phương pháp kiểm chứng:** Đối chiếu độc lập 100% mã nguồn (AST Python/TypeScript), DDL/ORM/Alembic, tài liệu SRS/UML/ADR/Spec Kit, lịch sử Git 253 commits, và chạy thực nghiệm read-only toàn bộ cổng kỹ thuật (`ruff`, `mypy --strict`, `lint-imports`, `check-api-contract.sh`, `pytest --cov --cov-branch`, `ng lint`, `ng test`, `ng build`).

---

## Tóm tắt Điều hành (Executive Verdict)

### Câu trả lời ngắn gọn: Bộ 7 báo cáo trong ảnh có đúng không?

**ĐÚNG KHOẢNG 90–93% VỀ MẶT DỮ KIỆN KỸ THUẬT, NHƯNG CÓ SAI SÓT NGHIÊM TRỌNG VỀ TOÁN HỌC CHẤM ĐIỂM RUBRIC, KẾT LUẬN QUÁ TAY DO LOẠI TRỪ `specs/`, VÀ BỎ SÓT 06 LỖ HỔNG LỚN TRONG REPO.**

Cụ thể, qua kiểm chứng thực nghiệm độc lập:
1. **Phần đáng tin cậy cao (`~92%` nhận định kỹ thuật đúng tới từng dòng code & mã băm SHA256):**
   - Toàn bộ các lỗi cốt lõi mà bộ báo cáo `01..06` chỉ ra đều **CÓ THẬT 100%**: lộ `GOOGLE_CLIENT_SECRET` (`GOCSPX...gGei`) trong commit `a5e52820ee` trên 42 refs + khóa đối xứng Fernet hợp lệ tại `docker-compose.yml:112`; 2 cổng test CI đang ĐỎ ngay tại `HEAD` (`94,21% < 95%` branch coverage BE & `5/936` Vitest FE); 6 bug logic runtime thật (`BUG-W4-01..06`); lệch `16/37` bảng DB giữa `schema.sql` và tài liệu thiết kế; `0/47` Use Case có Acceptance Criteria; sai mật mã `Fernet = AES-256-GCM` trong `ADR-008:52`; 4 lỗi ảo giác trích dẫn học thuật (`RFC 5545 Deshpande`, sai DOI *Science*, nhầm số liệu SO 2023 & CHI '05); `684` link cứng `file:///Users/vuthang/...` trên 33 file `.md`; và thiếu các minh chứng bắt buộc kích hoạt Gate `G3`, `G6`, `G7` (cùng nguy cơ `G1`, `G2`, `G8`, `G10`).
2. **04 Lỗi Tính điểm & Áp sai Luật Rubric HCMUTE trong `File 00` và `File 06` (Cần sửa ngay để không hiểu sai điểm số):**
   - **Cộng sai số học ở dòng Tổng điểm (`00:L84`):** Cột *"Sau gói P0"* cộng đúng 12 thành phần là **`76,25 / 100`** nhưng báo cáo ghi **`~74,25 / 100`** (**lệch `-2,00` điểm**); cột *"Sau P0 + P1"* cộng đúng là **`87,75 – 95,25`** nhưng ghi **`88,0 – 95,5`** (**lệch `+0,25` điểm**).
   - **Vi phạm Nguyên tắc 3 & Mục 8 Rubric ở cột dự phóng P0 và P0+P1 (`00:L73,77,80–83`):** Rubric quy định cứng *"Thiếu minh chứng bắt buộc nào thì tiêu chí tương ứng không được xếp từ Mức 4 trở lên"*. Báo cáo `00` xếp công việc đồng bộ SRS/DB/UML (`WP-07..09` — Hồ sơ STT 6) và Test Plan/Coverage FE/Defect Log (`WP-10` — Hồ sơ STT 8) ở **P1**, còn viết Tiểu luận + Check đạo văn (`WP-12` — Hồ sơ STT 11) và làm Slide/Demo (`WP-14`) ở tận **P2**, nhưng lại chấm **Mức 4–5** cho `TC2.1, TC2.5, TC3, TC4` ngay từ cột *"Sau P0"* và *"Sau P0+P1"*! Thực tế nếu chỉ làm xong P0 mà chưa làm P1+P2 thì tổng điểm thật chỉ đạt **`56,50 – 60,75 / 100`** (không phải `74,25` hay `76,25`).
   - **Ghi sai khoảng Mức theo Bảng 1.1 Rubric (`00:L72,73,81` & `06:L55,110`):** Trên thang 10 (bước `0,5`), `5,5` thuộc trọn **Mức 2 (`4,0–5,5`)**, không phải `Mức 2–3`; `3,5` thuộc trọn **Mức 1 (`0–3,5` — Chưa đạt)**, không phải `Mức 1–2`. Trên thang 5 (bước `0,25`), `File 06:L55` ghi `"Mức 3 (2,75 – 3,0)"` là sai vì `2,75` thuộc **Mức 2 (`2,0–2,75`)** và Mức 3 TC2.6 bắt buộc có `≥ 1` lần auto-deploy.
   - **Chưa áp hệ quả trừ mức của Gate `G2`, đánh giá nhẹ `G6` và tự cộng `TC6` khi chưa hợp lệ:** Tại `HEAD`, cả 2 job CI đều đỏ và `0` CD nên **`G6` đang `TRIGGERED`** (không phải *"AT RISK"*); nếu nộp nguyên trạng repo không có chữ ký GVHD trên sổ tiến độ thì **`G2` kích hoạt** kéo `TC2.2` giảm 1 mức (`6,5 → 5,0`) và `TC2.4` giảm 1 mức (`5,0 → 3,5`); còn `TC6` hiện tại phải bằng **`0,0`** (thay vì `1,5`) do chưa chốt cam kết Bước 3 hợp lệ và thực nghiệm còn vướng `RISK-W6-01`.
3. **05 Nhận định Sai / Kết luận Quá tay / Nhầm File trong `File 01..04`:**
   - Chẩn đoán sai Cột 1 bảng RTM tại `CON-W2-15` (`Mục 5.1..5.6` **có tồn tại** trong `problem-definition.md`); bỏ quên toàn bộ đặc tả chuẩn `specs/001-multi-gateway-billing/` (`714` dòng khớp 100% 13 API & 27 cột ORM) do tự loại trừ thư mục `specs/`; đánh đồng public identifier `GOOGLE_CLIENT_ID` với khóa bí mật; trích dẫn nhầm `README.md:83` gốc thay vì `docs/decisions/README.md:83` & `.agents/skills/focusflow-backend/SKILL.md:67`; và một số sai lệch đếm file/dòng.
4. **06 Phát hiện Nghiêm trọng Bị Bỏ Sót Hoàn Toàn (False Negatives `NEW-01..06`):**
   - Nguy hiểm nhất là **6 script Python tự động sinh hàng loạt 13 báo cáo tiến độ tuần & WBS đang nằm công khai trong Git (`scratch/*.py`)** (bằng chứng trực diện đe dọa Mục 6 `V4` / Gate `G2`), xung đột phạm vi & CHECK constraint trong `specs/001-multi-gateway-billing/spec.md`, vi phạm kiến trúc `presentation/tasks.py` sửa thẳng ORM bỏ qua Use Case (nguyên nhân gốc sinh ra `BUG-W4-03`), và sự kiện mồ côi `StudySessionAbandonedEvent` không có consumer.

---

## Phần 1. Kết quả Kiểm chứng Thực nghiệm & Đính chính Từng Báo cáo (`00` – `06`)

### 1.1. Bảng Đối chứng Chạy Lệnh Thực tế (Empirical Ground-Truth trên `HEAD 8367d91`)

| Hạng mục đo lường | Lệnh kiểm chứng độc lập | Trạng thái | Kết quả thực tế đo được | Đánh giá độ khớp của Báo cáo cũ |
|---|---|---|---|---|
| **Backend Ruff Lint & Format** | `uv run ruff check . && uv run ruff format --check .` | 🟢 **PASS** | `0` lỗi lint (`0,00`/1k SLOC); `530 files already formatted` | **Đúng 100%** (File 05) |
| **Backend Mypy Strict** | `uv run mypy --strict src` | 🟢 **PASS** | `Success: no issues found in 352 source files` | **Đúng ở File 05** *(File 00/03/04 ghi nhầm `350` file)* |
| **Backend Architecture Contracts** | `uv run lint-imports --no-cache` | 🟢 **PASS** | `342 files, 1210 dependencies. Contracts: 5 kept, 0 broken` | **Đúng 100%** (File 04, 05) |
| **OpenAPI ↔ TypeScript Sync** | `bash scripts/check-api-contract.sh` | 🟢 **PASS** | `0 diff` giữa FastAPI OpenAPI 3.1 và `schema.d.ts` (`119` operations) | **Đúng 100%** (File 04, 05) |
| **Frontend ESLint** | `pnpm --dir frontend exec ng lint` | 🟢 **PASS** | `All files pass linting` (`0` lỗi, `0` cảnh báo) | **Đúng 100%** (File 05) |
| **Frontend Production Build** | `pnpm --dir frontend exec ng build --configuration production` | 🟡 **PASS (Warn)** | Build thành công, vượt budget `1.00 MB` đúng `12.48 kB` + 1 Sass `@import` warn | **Đúng 100%** (File 05) |
| **Backend Unit + AI Evals & Line Cov** | `uv run pytest tests/unit tests/ai_evals --cov=src --cov-branch` | 🟢 **PASS** | `1,180 passed, 1 skipped`; Line cov `26,779 / 34,875 = 76,79%` (`domain 91,62%`, `application 82,64%`, `harness 84,99%`) | **Đúng** *(chênh nhẹ `+0,11%` so với `76,68%` do bật `--cov-branch`)* |
| **Backend CI Branch-Cov Gate (95%)** | `coverage report --fail-under=95` (3 module hạt nhân) | 🔴 **FAIL (Exit 2)** | **`94,21%` (`3.563/3.782`) < `95%`** (`execution/public_api.py 92%`, `spatio_temporal_engine.py 94%`) | **Đúng tuyệt đối đến `0,01%`** (File 05) |
| **Frontend Unit Tests (Vitest)** | `pnpm --dir frontend exec ng test --watch=false` | 🔴 **FAIL (Exit 1)** | **`5 failed | 931 passed (936)`** ở `faq` (2), `features` (2), `how-it-works` (1) do `@defer` | **Đúng tuyệt đối** (File 05) |
| **Quét Secret Toàn lịch sử Git** | Quét regex & giải mã base64 trên `253` commits (`--all`) | 🔴 **FAIL** | (1) `a5e52820ee` (`42` refs) lộ thật `GOOGLE_CLIENT_SECRET = GOCSPX...gGei`; (2) `docker-compose.yml:112` lộ Fernet key 32-byte thật `hOS_br...fhU=`; (3) `checkpoint_pr_breakdown.md:5` lộ `antigravity-proxy-key` | **Đúng bản chất** *(cần tách rõ `GOOGLE_CLIENT_ID` không phải secret)* |
| **Phân tích Git & PR Governance** | `git log` / `shortlog` trên `HEAD` (`214`) & `main` (`209`) | 🟡 **Mixed** | `195/195` (`100%`) Conventional Commits; `9/14` tuần WBS (`64,3%`); Vũ Thắng `203/214` (`94,86%`) vs Đình Duẩn `11/214` (`5,14%`); `31/41` (`75,61%`) first-parent commits đẩy thẳng `main`; `8/8` PR tự merge | **Đúng 100%** (File 05) |

---

### 1.2. Đính chính Các Nhận định Sai, Quá tay hoặc Lệch số liệu trong Bộ 7 Báo cáo

| Báo cáo | Mã / Vị trí | Nội dung báo cáo cũ viết | Kết quả kiểm chứng Senior & Đính chính chuẩn xác |
|---|---|---|---|
| **File 02** | `CON-W2-15` (`L68`) | *"Cột 1 [bảng RTM] trỏ tới `Mục 5.1..5.6` không tồn tại"* | **`[SAI]`** — Cột 1 của bảng RTM (`docs/srs/srs-v1.3.md:2146`) ghi rõ nguồn tham chiếu là **`Problem Definition`** (`docs/requirements/problem-definition.md`), và trong file đó **CÓ ĐẦY ĐỦ `### 5.1` đến `### 5.6`** (`L189–221`). Lỗi thật sự của Cột 1 là tác giả trộn lẫn số mục của `problem-definition.md` (`5.1..5.6`) với số mục của chính `srs-v1.3.md` (`7.1..7.15`) trong cùng một ô. |
| **File 02** | `CON-W2-10` (`L59`) | *"4 FR (`FR-GOAL-003`, `FR-PLAN-004`, `FR-AVAIL-003`, `FR-TASK-002`) thiếu mục `Luồng ngoại lệ`"* | **`[BỎ SÓT NẶNG SỐ LƯỢNG]`** — Đếm toàn bộ 43 FR trong `docs/srs/srs-v1.3.md` thực tế có tới **`20/43 FR (46,5%)`** thiếu mục `Luồng ngoại lệ` (báo cáo bỏ sót 16 FR, và riêng `FR-QUOTA-001` thiếu luôn cả `Luồng chính`). |
| **File 02** | `CON-W2-15` & `CON-W2-21` | *"7 anchor TOC chết"* trong `srs-v1.3.md`; *"58 biểu thức LaTeX thô"* trong UC `.docx`; `FR-PLAN-02` ở `L837` | **`[LỆCH SỐ ĐẾM]`** — `srs-v1.3.md` có **`13` anchor TOC chết** (bỏ sót `L63, 65, 66, 70, 78, 83`); `user-survey-and-benchmarking.md` có **`4` anchor chết** (`L33, 34, 42, 43` thay vì 2); `FocusFlow_Use_Case_Specifications.docx` có **`86` biểu thức `$...$` thô trên `66` đoạn văn**; mã sai `FR-PLAN-02` nằm ở `use-case-specifications.md:853`. |
| **File 01** | `L46`, `CON-W1-04`, `CON-W1-12` | `Taskiq` xuất hiện ở `W11`; gộp `FocusFlow_PhamVi.md` có tên trường mới; lỗi dính chữ MSSV chỉ nêu ở `CLINIX.docx` | **`[LỆCH CHI TIẾT]`** — `Taskiq scheduler` xuất hiện từ **`Week 10.md` (`WBS 7.3`)**; `FocusFlow_PhamVi.md` không chứa tên trường (chỉ bản `.docx` có); và lỗi dính chữ `23110329Vũ Toàn Thắng` / `23110192Phan Đình Duẩn` nằm ngay trên bìa bản chính thức **`docs_ute/01_charter_sow/FocusFlow_PhamVi.docx`**. |
| **File 03** | `CON-W3-11` | *"Thiếu hoàn toàn ADR & đặc tả kiến trúc cho Multi-gateway Billing — toàn bộ docs chỉ nhắc PayOS/VNPay Sandbox"* | **`[KẾT LUẬN QUÁ TAY DO LOẠI TRỪ specs/]`** — Repo đã có trọn bộ đặc tả Spec Kit **`specs/001-multi-gateway-billing/`** (`spec.md`, `plan.md`, `data-model.md`, `contracts/billing-api.md` — `714` dòng) khớp **100% cả 13/13 endpoints, MoMo/VNPay/PayOS, 27 cột ORM và `BILLING_RELEASE_MODE=FREE_BETA`**. Vấn đề đúng là chưa đồng bộ từ `specs/` sang `ADR-011`, `docs/database/` và `SRS`. |
| **File 03 & 00** | `CON-W3-07`, `GAP-W3-04`, `00:L129` | Ghi lỗi mật mã `Fernet = AES-256-GCM` nằm tại **`README.md:83`** | **`[TRÍCH DẪN NHẦM FILE]`** — `README.md` gốc ở thư mục root không hề có lỗi này. Lỗi nằm ở **`docs/decisions/README.md:83`**, **`docs/decisions/ADR-008-security-architecture-and-tokens.md:52,56`** và **`.agents/skills/focusflow-backend/SKILL.md:67`**. |
| **File 03 & 04** | `RISK-W3-01`, `CON-W4-06` | Xếp chung `GOOGLE_CLIENT_ID` vào nhóm lộ khóa/secret cần gỡ như secret | **`[NHẦM BẢN CHẤT MẬT MÃ OAUTH2]`** — Trong Google Identity Services cho trình duyệt, `GOOGLE_CLIENT_ID` (`...apps.googleusercontent.com`) là định danh công khai (public identifier), không phải khóa bí mật. Lỗi của `GOOGLE_CLIENT_ID` là **lệch cấu hình giữa 2 project ID khác nhau** (`227549...` ở `docker-compose.yml:113` & `api.constant.ts:18` vs `408847...` ở `config.py:150`). Secret thật sự vi phạm TC2.4 là `GOOGLE_CLIENT_SECRET` (`a5e52820ee`) và khóa đối xứng Fernet `CALENDAR_ENCRYPTION_KEY` (`docker-compose.yml:112`). |
| **File 03 & 04** | `CON-W3-14`, `04:§1` | Ghi `State Machine nghiệp vụ (0)`; `350` file `.py`; `118` endpoints; `11` Taskiq tasks | **`[LỆCH SỐ ĐẾM]`** — Repo có sẵn **2 `stateDiagram-v2` hợp lệ** (`ADR-004:59` cho `workflow_runs` & `specs/001-multi-gateway-billing/spec.md:106` cho `PaymentTransaction`), dù đúng là `docs/uml/` thiếu State Machine cho 4 thực thể miền lõi. Backend `src/` có **`352` `.py`** (quên `src/__init__.py` & `src/main.py`), **`119` endpoints** (quên health check ở `main.py`), và **`13` `@broker.task`** (`6` account + `3` planning + `2` execution + `1` evaluation + `1` outbox relay). |
| **File 05, 06 & 00** | `05:L86`, `06:L16,55,110`, `00:L20,72–84` | `71` file báo cáo cũ; `69` file `docs/experiments/`; `Mức 3 (2,75–3,0)`; `5,5 = Mức 2–3`; `3,5 = Mức 1–2`; tổng điểm `74,25` & `88,0–95,5` | **`[LỆCH SỐ ĐẾM & SAI LUẬT RUBRIC]`** — Báo cáo cũ = **`61` file** (`47 + 14`); `docs/experiments/` = **`103` file tracked** (`104` file sạch trên đĩa); sửa toàn bộ lỗi cộng tổng, khoảng mức Mục 1.1, Gate `G2/G6` và trần Nguyên tắc 3 tại **Phần 3** bên dưới. |

---

## Phần 2. Sáu Lỗ hổng Nghiêm trọng Bị Bộ Báo cáo Cũ Bỏ Sót (`NEW-01` .. `NEW-06`)

Đây là các rủi ro thực tế nằm ngay trong repo hiện tại nhưng chưa được báo cáo nào từ `00` đến `06` cảnh báo:

### `NEW-01` [CRITICAL — Rủi ro Đạo văn/Làm chủ Mục 6 `V4` & Gate `G2`] Lộ 6 Script Python tự sinh hàng loạt Báo cáo Tiến độ Tuần & WBS ngay trong Git (`scratch/*.py`)
- **Bằng chứng thực tế:** Chạy `git ls-files scratch outputs artifacts` phát hiện **88 tệp tạm/công cụ nội bộ đang được track công khai trên Git**, đặc biệt là 6 script tại thư mục gốc `scratch/`:
  - `scratch/generate_all_reports.py` (525 dòng) & `scratch/build_status_reports.py` (192 dòng)
  - `scratch/make_all_wbs_docs.py` (694 dòng), `scratch/build_all_wbs_docx.py` (232 dòng), `scratch/generate_wbs_docx.py` (251 dòng)
  - `scratch/generate_excel.py` (490 dòng) + bản Excel WBS thứ 3 lệch SHA tại `outputs/updated_wbs_plan/FocusFlow-Work-Breakdown-Structure-with-Gantt-Chart.xlsx`.
- **Tác động Rubric:** Đợt 1 nhận thấy metadata `core.xml` của các file `Week 05..13.docx` trùng ngày tạo nhưng không phát hiện các script sinh hàng loạt này đang nằm ngay ở thư mục gốc của repo! Khi Hội đồng kiểm tra Git repository (Hồ sơ STT 4), việc để nguyên `scratch/generate_all_reports.py` kết hợp với `0 commit` ở Tuần 1–4 sẽ gây nghi ngờ nghiêm trọng về tính xác thực của Sổ theo dõi tiến độ hằng tuần (**Bước 3 / Gate G2 / Mục 6 V4**).

### `NEW-02` [CRITICAL — Xung đột Phạm vi & Vỡ Ràng buộc DB] Mâu thuẫn giữa `specs/001-multi-gateway-billing/spec.md` với Phạm vi Đề tài & `schema.sql`
- **Bằng chứng thực tế:** Do tự loại trừ `specs/`, bộ audit cũ bỏ sót 2 xung đột trực diện trong `specs/001-multi-gateway-billing/spec.md`:
  1. Dòng `L1, L14–25`: Đặc tả tích hợp cổng thanh toán **Production thật** (`https://api-merchant.payos.vn`, `https://payment.momo.vn`, `https://pay.vnpay.vn/vpcpay.html`) và gói **`PREMIUM_YEARLY` (`990.000 VNĐ / 365 ngày`)** — mâu thuẫn trực tiếp với giới hạn Out-of-Scope trong `docs_ute/01_charter_sow/FocusFlow_PhamVi.md:114` (*"chỉ tích hợp trên môi trường cổng thanh toán thử nghiệm sandbox"*) và `docs/srs/srs-v1.3.md`.
  2. Dòng `L74`: Quy định khi hết hạn gói sẽ ghi `schedule_change_logs.trigger_type = "TIER_DOWNGRADE_EDF"`, **vi phạm trực tiếp `CHECK` constraint `chk_sched_change_logs_trigger` tại `docs/database/schema.sql:675`** (chỉ chấp nhận `'DOMINO_SHIFT'`, `'MANUAL_EDIT'`, `'AI_REPLAN'`, `'CALENDAR_SYNC'`).

### `NEW-03` [HIGH — Vi phạm Kiến trúc Hexagonal & Nguyên nhân gốc của `BUG-W4-03`] Tầng `presentation/tasks.py` & `billing_router.py` thao tác trực tiếp ORM / Concrete Adapters bỏ qua Use Case
- **Bằng chứng thực tế:** `AGENTS.md §4` và `.agents/skills/focusflow-backend/SKILL.md:44` quy định bất biến: *"`Depends`/`TaskiqDepends` chỉ ở `presentation/deps.py`. Router và Taskiq task gọi cùng một use case."* Tuy nhiên (do `import-linter` cho phép chiều `presentation → infrastructure`):
  - `backend/src/execution/presentation/tasks.py:11–14, 54–250`, `backend/src/account/presentation/tasks.py:6–12`, và `backend/src/planning/presentation/tasks.py:62–65` import trực tiếp SQLAlchemy ORMs (`TaskORM`, `StudySessionORM`, `OutboxEventORM`, `async_session_factory`) và viết hàng trăm dòng logic nghiệp vụ sửa thẳng bảng DB trong `tasks.py` mà **không đi qua Application Use Case**. Đây chính là nguyên nhân gốc rễ tạo ra `BUG-W4-03` (Use Case có gọi `sync_task_lifecycle_to_blocks`, còn `tasks.py` sửa thẳng `TaskORM` nên bỏ rơi `schedule_blocks`).
  - `backend/src/account/presentation/billing_router.py:39–41` import trực tiếp 3 concrete infrastructure adapters (`MoMoPaymentAdapter`, `PayOSPaymentAdapter`, `VNPayPaymentAdapter`) ngay trong router thay vì qua `deps.py`.

### `NEW-04` [HIGH — Bẫy Vấn đáp Mục 6] Dead Outbox Event: `StudySessionAbandonedEvent` bắn vào Outbox nhưng có `0` Consumer
- **Bằng chứng thực tế:** `backend/src/execution/presentation/tasks.py:134–150` ghi sự kiện `StudySessionAbandonedEvent` vào bảng `outbox_events` (và export tại `execution/public_api.py:295`), nhưng quét toàn bộ `backend/src/` xác nhận **không có bất kỳ Outbox handler/consumer nào đăng ký lắng nghe sự kiện này**. Nếu Hội đồng bốc ngẫu nhiên dòng này ở Bước 6.2 và hỏi *"Sự kiện này phát ra để Bounded Context nào xử lý?"*, sinh viên trả lời theo suy đoán sẽ dính ngay lỗi không nắm mã nguồn (**Mục 6 `V1/V2`**).

### `NEW-05` [MEDIUM — Thiếu điều kiện Mức 5 TC2.1] Thiếu Mô hình Quy trình Nghiệp vụ (Business Process / Swimlane Diagrams)
- **Bằng chứng thực tế:** Rubric TC2.1 Mức 5 yêu cầu tách biệt *"có mô hình quy trình nghiệp vụ"* bên cạnh yêu cầu *"≥ 4 loại sơ đồ thiết kế"*. Sau khi nhóm xóa toàn bộ Activity Diagrams khỏi `docs/uml/` (`docs/uml/srs-uml-audit-report.md:34`), trong `srs-v1.3.md` chỉ còn 2 flowchart tổng quan cấp cao (`L100, L270`), thiếu hẳn sơ đồ quy trình nghiệp vụ phân làn (Swimlane/Activity) cho các luồng SRL cốt lõi.

### `NEW-06` [MEDIUM — Độ phủ Type Contract FE & Rò mã nội bộ rộng hơn báo cáo]
- **Bằng chứng thực tế:**
  - Ngoài 5 file `.model.ts` nêu ở File 04, quét toàn bộ 20 service/store gọi `HttpClient` cho thấy **12/18 service nghiệp vụ cốt lõi** (`dashboard.service.ts`, `roadmap.service.ts`, `schedule.service.ts`, `task.service.ts`, `auth.service.ts`, `analytics.service.ts`, `availability.service.ts`, `profile.service.ts`, `settings.service.ts`...) dùng `.get<unknown>()` kèm hàm mapper viết tay thay vì import kiểu trực tiếp từ `schema.d.ts`.
  - Lọc bỏ toàn bộ HTML comments `<!-- ... -->`, giao diện người dùng hiện còn **68 vị trí hiển thị trực tiếp mã tài liệu kỹ thuật**, bao gồm cả `FR-GOAL-002`, `FR-PLAN-001`, `FR-PLAN-002`, `FR-AUTH-003`, `FR-PROFILE-001`, `FR-PROFILE-002`, `OS-01`, `OS-03`, `ADR-008` (bên cạnh `UC-xx`, `BUSR-xx`, `reschedule_count`).
  - `.agents/skills/srs-trace/SKILL.md:19,30,32` trỏ tới 3 file đã xóa (`srs-v1.0.md`, `sequence-diagrams.md`, `state-machines.md`) và `.agents/skills/focusflow-backend/SKILL.md:30,67` lặp lại cả 2 lỗi kiến trúc cũ (gán Calendar Sync vào `execution` và ghi `Fernet/AES-GCM`).

---

## Phần 3. Phiếu Chấm Điểm Chuẩn Hóa Lại 100% Theo Luật Rubric HCMUTE

> **Quy tắc chấm bắt buộc đã hiệu chỉnh:**
> 1. **Đúng bước điểm & khoảng mức Mục 1.1:** Thang 10 & 15 bước `0,5` (`Mức 1: 0–3,5 | Mức 2: 4,0–5,5 | Mức 3: 6,0–7,0 | Mức 4: 7,5–8,5 | Mức 5: 9,0–10,0`); Thang 5 bước `0,25` (`Mức 1: 0–1,75 | Mức 2: 2,0–2,75 | Mức 3: 3,0–3,5 | Mức 4: 3,75–4,25 | Mức 5: 4,5–5,0`).
> 2. **Áp đúng Gate `G1–G10` (Mục 7):** Tách rõ 2 kịch bản Hiện tại: **(A) Nghiêm ngặt chỉ tính hồ sơ đang có trong Repo** (`G1` chặn bảo vệ; nếu chấm điểm thì `G2` trừ 1 mức `TC2.2` & `TC2.4`, `G3` khóa `TC2.3 ≤ 2,75`, `G6` khóa `TC2.6 ≤ 2,75`, `G7` khóa `TC2.7 ≤ 1,75`, cộng nguy cơ `0đ` toàn bài nếu dính `V3/V4`), và **(B) Đã có bản cứng ký GVHD ở trường & cấp quyền repo** (gỡ `G1, G2, G8` hành chính).
> 3. **Áp nghiêm Nguyên tắc 3 & Mục 8:** Không tiêu chí nào được chấm từ Mức 4 trở lên khi gói việc tạo ra Hồ sơ minh chứng bắt buộc Mục 8 của tiêu chí đó chưa được thực hiện!

| STT | Tiêu chí đánh giá | Max | Hiện tại (A: Chỉ tính Repo \| B: Có giấy ký G1/G2) | Nếu chỉ xong P0 của File 00 *(Áp đúng trần Mục 8)* | Sau Lộ trình Đề xuất Hoàn chỉnh *(Đủ 4 Sprint)* | Giải trình hiệu chỉnh so với `File 00` |
|---|---:|---|---|---|---|---|
| **1** | **TC1.** Tính thực tiễn & hiểu biết vấn đề | **10** | **Mức 2**: `5,0` \| `5,5` | **Mức 4**: `8,0 – 8,5` *(còn 3 SQL KPI sai ở P1)* | **Mức 5**<br>`9,0 – 9,5` | Sửa nhãn sai `Mức 2–3` → **`Mức 2`** (`0` stakeholder thực). Lên Mức 5 khi đủ `≥ 3` phỏng vấn / `≥ 30` phiếu khảo sát + sửa 3 SQL KPI + ký chốt Bước 3. |
| **2.1** | **TC2.1.** Phân tích nghiệp vụ, đặc tả & thiết kế | **10** | **Mức 2**: `5,0` \| `5,5` | **Mức 2**: `5,5` *(File 00 chấm sai `7,5` vì P0 chưa sửa SRS/DB/UML!)* | **Mức 5**<br>`9,0 – 9,5` | Sửa nhãn `Mức 2–3` → **`Mức 2`** (`0/47` UC AC, khớp ngẫu nhiên `< 60%`). Lên Mức 5 sau khi đồng bộ DB/UML/SRS + 100% AC + Swimlane/Sequence/State/Deployment. |
| **2.2** | **TC2.2.** Mức độ hoàn thiện sản phẩm & khối lượng | **10** | **Mức 2 (`G2`)**: `5,0` \| **Mức 3**: `6,5` | **Mức 4**: `8,0` | **Mức 5**<br>`9,0 – 9,5` | Bổ sung hệ quả **Gate G2** giảm 1 mức (`6,5 → 5,0`) nếu thiếu sổ ký GVHD. Lên Mức 5 khi có Staging/Prod công khai người dùng thật truy cập + vá 6 bug + ẩn mã kỹ thuật trên UI. |
| **2.3** | **TC2.3.** Làm chủ & kiểm soát LLM / Agentic AI | **5** | **Mức 2 (`G3`)**: `2,00` | **Mức 4–5**: `4,25 – 4,50` | **Mức 5**<br>`4,50 – 5,00` | Đang kích hoạt **G3** (`0` AI Usage Log). Có sẵn kho bằng chứng audit/eval rất mạnh để đạt tối đa `4,50 – 5,00` khi lập `docs/ai-usage-log.md` chuẩn + luyện vấn đáp. |
| **2.4** | **TC2.4.** Chất lượng mã nguồn & quản lý chất lượng | **10** | **Mức 1 (`G2`)**: `3,5` \| **Mức 2**: `5,0` | **Mức 3 (trần Mục 8)**: `7,0` *(README còn gãy ở P0)* | **Mức 4**<br>`8,0 – 8,5` | Bổ sung **G2** giảm 1 mức (`5,0 → 3,5`). Khó đạt Mức 5 tuyệt đối do lịch sử `75,6%` direct push `main` & `64,3%` tuần WBS, nhưng chắc chắn đạt đỉnh **Mức 4 (`8,0 – 8,5`)** sau khi scrub secret + sửa `README` + lập Tech Debt Register. |
| **2.5** | **TC2.5.** Kiểm thử phần mềm | **5** | **Mức 3 (trần Mục 8)**: `3,25` | **Mức 3 (trần Mục 8)**: `3,50` *(File 00 chấm sai `4,0` khi thiếu STT 8!)* | **Mức 5**<br>`4,50 – 5,00` | Sau riêng P0 vẫn thiếu Master Test Plan, FE coverage & Defect Log (Hồ sơ STT 8) nên bị chặn `≤ 3,50`. Đủ bộ STT 8 + CI integration + A11y sẽ đạt trọn **Mức 5**. |
| **2.6** | **TC2.6.** Triển khai CI/CD & vận hành | **5** | **Mức 2 (`G6 TRIGGERED`)**: `2,25` | **Mức 4**: `3,75 – 4,25` | **Mức 4–5**<br>`4,25 – 4,75` | Đổi trạng thái `G6` sang **`TRIGGERED`** tại `HEAD`. Đạt Mức 4 (`≥ 5` lần auto-deploy) hoặc Mức 5 (`≥ 10` lần auto-deploy, đủ 6 chặng + monitoring/alerting). |
| **2.7** | **TC2.7.** Thực nghiệm người dùng & cải tiến | **5** | **Mức 1 (`G7 TRIGGERED`)**: `0,50` | **Mức 4–5**: `4,25 – 4,50` | **Mức 5**<br>`4,50 – 5,00` | Đang kích hoạt **G7** (`0` người dùng thực). Cần `N ≥ 10` người dùng thật ngoài lớp, TSR `≥ 90%`, SUS `≥ 80` và `≥ 1` vòng cải tiến đo lại Trước–Sau. |
| **3** | **TC3.** Chất lượng bài thuyết trình *(độ sẵn sàng)* | **10** | **Mức 1**: `2,0*` | **Mức 1–2**: `4,0*` *(P0 vẫn `0` Slide, `0` Demo Script!)* | **Mức 5**<br>`9,0 – 9,5` | Khắc phục lỗi của `File 00` chấm `7,5` (sau P0) và `9,0–9,5` (sau P0+P1) khi chưa làm Slide/Demo Script! Đưa Slide + Live Demo lên Sprint bắt buộc trước bảo vệ. |
| **4** | **TC4.** Tổng hợp kiến thức, Tiểu luận & TLTK | **10** | **Mức 1 (trần Mục 8)**: `3,5` | **Mức 1**: `3,5` *(P0 vẫn `0` Tiểu luận & `0` Check đạo văn STT 11!)* | **Mức 5**<br>`9,0 – 9,5` | Sửa nhãn `Mức 1–2` → **`Mức 1`**. Khắc phục lỗi nghiêm trọng của `File 00` đẩy việc viết Tiểu luận & Check đạo văn xuống P2 nhưng vẫn tính `9,0–9,5` ở P0+P1! |
| **5** | **TC5.** Trả lời câu hỏi Hội đồng *(độ sẵn sàng)* | **15** | **Mức 2**: `7,5*` | **Mức 3**: `10,0*` | **Mức 5**<br>`13,5 – 14,5` | Tăng lên Mức 5 khi dọn sạch toàn bộ bẫy Mục 6 (`NEW-01..04`, `ADR-008`, `RFC 5545`, `CobHub`) và cả 2 SV diễn tập trả lời 3 phút/câu. |
| **6** | **TC6.** Các kết quả nổi bật *(không chia mức)* | **5** | **`0,00`** *(chưa hợp lệ)* | **`0,00`** *(chưa đối chứng API công khai ở P0)* | **Điểm thưởng**<br>`4,00 – 5,00` | Đưa điểm hiện tại từ `1,5` về **`0,00`** đúng quy định Mục 4 & Mục 5. Mở khóa `4,0–5,0` sau khi chạy đối chứng API Gemini chính thức & chuẩn hóa 1 biểu giá USD. |
| | **TỔNG ĐIỂM (Thang 100)** | **100** | **`39,00 / 100`** *(Repo-only; hoặc **Không đạt do G1** / **`0đ` nếu V3–V4**)*<br>**`43,50 / 100`** *(Nếu đã có giấy ký G1/G2)* | **`58,25 – 59,25 / 100`**<br>*(Sửa lỗi cộng sai `74,25` vs `76,25` & áp đúng trần Mục 8)* | **`88,25 – 95,25 / 100`**<br>*(Tương đương **8,8 – 9,5 / 10** — Xuất sắc)* | Chứng minh rõ: **Không thể bỏ qua P1 hoặc P2** — phải tái cấu trúc thành **4 Sprint song song** dưới đây mới đạt ngưỡng Xuất sắc `88,25 – 95,25`! |

---

## Phần 4. Giải pháp Đề xuất Toàn diện & Kiến trúc Khắc phục Cụ thể (Senior Remediation Plan)

> **Sai lầm chiến lược cần tránh từ `File 00`:** `File 00` xếp **Viết Tiểu luận + Kiểm tra đạo văn (`TC4` — 10đ)** và **Slide + Kịch bản Demo + Diễn tập Phản biện (`TC3 + TC5` — 25đ)** vào nhóm **P2 (ưu tiên thấp cuối cùng)**. Ở góc nhìn Senior Quản trị Dự án, **35/100 điểm này cộng với 12 Hồ sơ bắt buộc Mục 8 là đường găng (Critical Path) không thể cắt giảm**. Giải pháp tối ưu cho nhóm 2 thành viên (**Vũ Toàn Thắng** & **Phan Đình Duẩn**) là chia tải **2 luồng song song qua 4 Sprint ngắn**, đồng thời giải quyết luôn bài toán cân bằng đóng góp Git/Hồ sơ của thành viên thứ 2 (`5,14%` commit hiện tại).

---

### Nhóm Giải pháp 1 — Khẩn cấp Bảo mật, Vệ sinh Git & Triệt tiêu Bẫy Đạo văn Mục 6 (`Sprint 1 — Làm ngay trong Ngày 1`)

1. **Quy trình 5 bước xử lý triệt để Lộ Khóa Bí mật (Gỡ FAIL `0 secrets` TC2.4 & mở khóa G8):**
   - **Bước 1 (Thu hồi ngay lập tức):** Đăng nhập Google Cloud Console của project chứa OAuth Client, **Revoke / Rotate ngay `GOOGLE_CLIENT_SECRET` (`GOCSPX...gGei`)** đã lộ ở commit `a5e52820ee` và lưu biên bản/ảnh chụp màn hình thời điểm thu hồi (làm bằng chứng phòng thủ nếu Hội đồng hỏi).
   - **Bước 2 (Xóa khóa đối xứng Fernet trong `HEAD`):** Tại `docker-compose.yml:112`, đổi `CALENDAR_ENCRYPTION_KEY: ${CALENDAR_ENCRYPTION_KEY:-hOS_brn4...=}` thành `${CALENDAR_ENCRYPTION_KEY:?CALENDAR_ENCRYPTION_KEY is required in .env}` (hoặc cấu hình khóa dev-only rõ ràng trong `.env.example` sinh động bằng script khởi tạo, tuyệt đối không hardcode khóa thật trong `docker-compose.yml`).
   - **Bước 3 (Đồng nhất `GOOGLE_CLIENT_ID` qua Runtime Config):** Chốt 1 OAuth Client ID duy nhất trong `.env.example`; xóa chuỗi hardcode ở `docker-compose.yml:113`, `backend/src/shared_kernel/config.py:150–152` và `frontend/src/app/constant/api.constant.ts:18` (truyền qua endpoint cấu hình công khai hoặc `environment.ts` nhất quán).
   - **Bước 4 (Tẩy lịch sử Git an toàn):** Sao lưu repo ra bản mirror dự phòng, sau đó chạy `git filter-repo --replace-text expressions.txt` để thay thế chuỗi `GOCSPX...gGei` và `antigravity-proxy-key` xuyên suốt toàn bộ 253 commits trước khi cấp quyền đọc repository cho Hội đồng.
   - **Bước 5 (Chốt chặn tự động):** Đưa `gitleaks detect --source . -v` vào `.github/workflows/quality.yml` và xuất báo cáo JSON sạch đính kèm vào **Hồ sơ STT 7**.

2. **Dọn sạch 100% "Mìn nổ chậm" Mục 6 (`V1–V4`) đang nằm trong Git Working Tree:**
   - **Xóa ngay file cấu hình ngoại lai:** `git rm .agents/rules/rule.md` (chứa `EmotionService`, `emotion_memory`, `learning_plans` từ dự án khác) và `git rm scripts/grant_unlimited_quota.py` (chứa email cá nhân + nối chuỗi SQL).
   - **Gỡ 88 file script/build tạm khỏi Git (`NEW-01`):** Di chuyển hoặc xóa `scratch/*.py`, `outputs/updated_wbs_plan/`, `artifacts/docx_build/` khỏi nhánh nộp chính thức (`git rm -r scratch outputs artifacts/docx_build`) và thêm vào `.gitignore`.
   - **Chốt dứt điểm 13 file trạng thái `D` (`FN-08`):** Gỡ 6 liên kết đang trỏ tới `docs/mentor-alignment-and-gap-report.md` (trong `data-dictionary.md:14`, `business-goals-and-kpis.md`, `user-survey-and-benchmarking.md`), xóa mục *"Góc nhìn Cố vấn Khóa luận"* và link `../../brain/...` (`use-case-specifications.md:10`), sau đó commit sạch working tree.

---

### Nhóm Giải pháp 2 — Phẫu thuật Codebase, Vá 6 Runtime Bugs & Đưa 100% Cổng Test/CI Về Xanh (`Sprint 1–2`)

#### 2.1. Thiết kế bản vá chuẩn Kiến trúc Hexagonal cho Backend (`TC2.2, TC2.4`)
| Mã lỗi | File can thiệp chính | Giải pháp kỹ thuật chuẩn Senior (Minimal & Root-Cause Fix) |
|---|---|---|
| **`BUG-W4-01`**<br>*(Google Calendar tự chặn chính nó)* | `account/application/use_cases/calendar/handle_google_calendar_oauth_callback_use_case.py:142`<br>& `calendar_connection_query_adapter.py:63`, `weekly_availability_query_adapter.py:123`, `effective_availability_service.py:354` | **Sửa kép (Write + Read Defense):** (1) Khi khởi tạo lịch phụ `"FocusFlow"` (`external_cal_id != "primary"`), chỉ đặt `source_cals = ["primary"]` (không đưa lịch đích xuất của FocusFlow vào danh sách lịch bận nguồn); (2) Ở cả 3 nơi đọc `source_calendars_json` gọi `freeBusy`, lọc phòng thủ `[cid for cid in source_cals if cid == "primary" or cid != conn.external_calendar_id]` để sửa tự động luôn cho các bản ghi đã lưu trong DB + viết 1 unit test tái hiện. |
| **`BUG-W4-02`**<br>*(Overdue Sweeper trễ 24h UTC vs ICT)* | `execution/presentation/tasks.py:165–189` → chuyển vào Use Case | Join/truy vấn `UserORM.timezone` (mặc định `'Asia/Ho_Chi_Minh'`), tính `user_today = current_time.astimezone(ZoneInfo(tz)).date()` cho từng nhóm múi giờ người dùng thay vì `current_time.date()` theo UTC. |
| **`BUG-W4-03` + `NEW-03` + `NEW-04`**<br>*(Bypass Use Case, Orphan `schedule_blocks` & Dead Event)* | `execution/presentation/tasks.py:54–250`, `execution/application/use_cases/`, `planning/` Outbox handler | **Trả đúng ranh giới Hexagonal:** Rút logic quét phiên treo & quá hạn từ `presentation/tasks.py` vào Application Use Cases (`AbandonStaleStudySessionsUseCase`, `FlagOverdueTasksUseCase`), inject qua `deps.py` (`billing_router.py:39–41` tương tự chuyển 3 payment adapters sang `deps.py`). Đăng ký Outbox consumer tại `planning` nhận `StudySessionAbandonedEvent` để giải phóng/hủy các `schedule_blocks` trạng thái `PLANNED` của task bị trả về Backlog (vừa sửa sạch `BUG-W4-03`, vừa xóa dead event `NEW-04`!). |
| **`BUG-W4-04`**<br>*(Chồng lấn ca xuyên đêm Mode B)* | `account/domain/models/availability.py:170–207` | Trong `WeeklySchedule.validate_invariants()`, chiếu tất cả các ca trong tuần sang trục thời gian liên tục `[0, 10080)` phút (`day_idx * 1440 + start_min` tới `(day_idx + end_day_offset) * 1440 + end_min`, tách phần tràn `> 10080` vòng về đầu tuần `[0, overflow)`) rồi sort và kiểm tra giao nhau trong `O(N log N)`. |
| **`BUG-W4-05`**<br>*(Trần `actual_minutes` & Takeaway)* | `execution/presentation/schemas/execution_schemas.py:214–248` & `execution/domain/models/study_session.py:377` | Thêm `le=1440` cho `actual_minutes` và `max_length=5000` cho `takeaway_content` ở Pydantic schema; tại Domain `StudySession`, chặn `actual_minutes <= elapsed_wall_clock_minutes + 5` (grace tolerance cho trễ mạng). |
| **`CON-W4-02..05`**<br>*(Overdue quota, dead param, JWT body)* | `proposal_management_use_cases.py:2682`, `spatio_temporal_engine.py:3367`, `auth_router.py` / `auth.service.ts:191` | (1) Đồng bộ tài liệu SRS ghi rõ `OVERDUE_RECOVERY` dùng Deterministic Engine **không trừ AI Quota** (hợp lý về mặt sản phẩm, người dùng không bị phạt quota khi dời lịch) và bỏ `reservation_id` giả; (2) Thực thi trừ `buffer_minutes_per_week` vào quỹ dung lượng tuần trong `spatio_temporal_engine.py` (hoặc ghi rõ deprecate); (3) Bỏ lưu `accessToken` trong memory object của `auth.service.ts:191` để thuần 100% HttpOnly cookie. |

#### 2.2. Thiết kế bản vá cho Frontend & Làm Xanh 2 Cổng Test CI (`TC2.2, TC2.5`)
1. **Sửa ngay 5 Vitest tests đang đỏ (`faq`, `features`, `how-it-works`):** Cấu hình `DeferBlockBehavior.Playthrough` trong `TestBed.configureTestingModule({ deferBlockBehavior: DeferBlockBehavior.Playthrough })` (hoặc gọi `const deferBlocks = await fixture.getDeferBlocks(); for (const b of deferBlocks) await b.render(DeferBlockState.Complete);`) để render nội dung bên trong `@defer` khi chạy unit test.
2. **Đưa Backend Branch-Coverage Gate vượt `≥ 95%`:** Bổ sung 4–6 unit tests nhắm trúng các nhánh rẽ biên còn thiếu tại `backend/src/execution/public_api.py` (đang `92%`) và `backend/src/planning/application/services/spatio_temporal_engine.py` (đang `94%`) để kéo tổng từ `94,21%` lên `≥ 95,5%`.
3. **Vá `BUG-W4-06` (Dashboard Loading Skeleton & Error State):** Trong `dashboard.service.ts:339`, tách signal `readonly error = signal<string | null>(null)` trong `catchError` thay vì gán lặng lẽ `EMPTY_DASHBOARD_SUMMARY`; trong `dashboard.component.html:21`, kiểm tra `@if (isLoading()) { <app-dashboard-skeleton /> } @else if (error()) { <p-message / nút Thử lại> } @else if (isNewUser()) { ... }`.
4. **Dọn sạch 68 vị trí lộ mã kỹ thuật trên UI (`NEW-06`) & giảm warning bundle:** Xóa các tiền tố `(FR-GOAL-002)`, `UC-xx`, `BUSR-xx`, `OS-01`, `ADR-008`, `reschedule_count` khỏi text hiển thị cho người học; chuyển `@import` sang `@use` trong `frontend/src/styles.scss:1` và lazy-load component nặng để đưa initial bundle xuống `≤ 1.00 MB`.

---

### Nhóm Giải pháp 3 — Nâng cấp CI/CD Đủ 6 Chặng, Docker Production & Môi trường Staging Công khai (`Sprint 2 — Gỡ Gate G6 & Đẩy TC2.6, TC2.2`)

1. **Vá 5 lỗi cấu hình Hạ tầng / Ops phát hiện ở Wave 6:**
   - `backend/Dockerfile`: Copy cả `pyproject.toml` và `uv.lock`, chạy `uv sync --frozen --no-dev`, tạo non-root user `focusflow`, và copy đúng `supervisord.prod.conf`.
   - `scripts/ops/restore_postgres.sh`: Parse biến `DATABASE_URL` khi truyền vào và bọc nháy kép `"$TARGET_DB"` / kiểm tra regex `^[a-zA-Z0-9_]+$` chống command/SQL injection.
   - `frontend/nginx.prod.conf`: Nâng `proxy_read_timeout 330s;` cho các route SSE `/api/v1/planning/` (khớp Multi-Wave timeout `300s`) và thêm header `Strict-Transport-Security`, `X-Content-Type-Options`, `Content-Security-Policy`.
   - `backend/src/shared_kernel/infrastructure/logging.py`: Gắn `ProcessorFormatter` của `structlog` cho root stdlib logger và khởi tạo tại entrypoint của Taskiq worker.
2. **Mở rộng `.github/workflows/quality.yml` thành Pipeline 6 Chặng chuẩn Mức 5 TC2.6:**
   - **Chặng 1 — Static & Architecture Gate:** `ruff`, `mypy --strict`, `lint-imports`, `ng lint`, `check-api-contract.sh`.
   - **Chặng 2 — Automated Multi-Layer Tests & Coverage:** Chạy cả `tests/unit`, `tests/integration` (kích hoạt 162 integration tests bị bỏ quên!), `tests/ai_evals`, Vitest có `@vitest/coverage-v8`, và đủ `10/10` Playwright specs (kèm `@axe-core/playwright` kiểm A11y). Upload artifact báo cáo coverage BE + FE (**Hồ sơ STT 8**).
   - **Chặng 3 — Security & Dependency Scan:** `gitleaks`, `uv run pip-audit`, `pnpm audit --audit-level=high` (xuất artifact cho **Hồ sơ STT 7**).
   - **Chặng 4 — Docker Build & Registry Push:** Đóng gói image `backend` & `frontend` đẩy lên `ghcr.io` gắn tag SemVer + Git SHA.
   - **Chặng 5 — Automated Staging Deployment:** Tự động deploy qua SSH / Webhook lên 1 VPS công khai có tên miền HTTPS thật (ví dụ qua Cloudflare Tunnel / Caddy trên VPS sinh viên, chạy `LLM_PROVIDER` thật cho demo hoặc cấu hình biến môi trường an toàn qua GitHub Actions Secrets). Tích lũy **≥ 5–10 lần auto-deploy xanh** trải qua các PR sửa lỗi từ nay đến ngày bảo vệ.
   - **Chặng 6 — Post-Deploy Smoke Check & Monitoring/Alerting:** Kiểm tra `/api/health` tự động sau deploy (rollback image tag cũ nếu fail) + gắn **Uptime Kuma / BetterStack + Sentry DSN** gửi cảnh báo về Email/Telegram/Discord để đạt trọn điều kiện *"Monitoring và cảnh báo"* của **TC2.6 Mức 5**.

---

### Nhóm Giải pháp 4 — Chiến lược "Single Source of Truth" Đồng bộ Tài liệu, CSDL, UML & SRS (`Sprint 2–3 — Đẩy TC2.1 lên Mức 5`)

Thay vì sửa tay rời rạc hàng chục file dễ phát sinh lệch mới, áp dụng quy trình **Code & DDL làm Nguồn Chân Lý Duy Nhất**:

1. **Đồng bộ CSDL 6 chiều trong 1 lần chuẩn hóa (`WP-07`):**
   - Chạy `alembic upgrade head` (tới `0018`) rồi dump lại `docs/database/schema.sql` để có cột `users.notification_preferences` (36 bảng miền + `alembic_version`).
   - Viết 1 script kiểm tra đối chiếu tự động (`scripts/verify_doc_schema_sync.py` — lưu trong `scripts/quality/`) đọc AST từ `docs/database/schema.sql` đối soát 100% tên bảng, cột, kiểu dữ liệu, nullability, enum CHECK và 60 FKs / 69 Indexes với `docs/database/data-dictionary.md`, `docs/database/database-schema-design.md`, `docs/database/schema.dbml` và `docs/uml/database-schema.puml`, sau đó xuất lại ảnh PNG ERD mới.
   - Sửa 3 câu SQL đo KPI trong `docs/requirements/business-goals-and-kpis.md` chạy thực thi thành công trên PostgreSQL 16 thật!
2. **Chốt Minh bạch Phạm vi & Đồng bộ SRS + 47 Use Cases + Spec Kit (`WP-09` + `NEW-02`):**
   - **Xử lý 5 tính năng chưa code (`GDPR Delete`, `AI Micro-Stepping`, `Reset Ritual API`, `What-if Simulation`, `Admin User/Quota Management`):** Theo đúng Nguyên tắc 2 của Rubric (*"Hợp lý so với mục tiêu và sản phẩm đã thống nhất ở Bước 3"*), chuyển dứt khoát 5 mục này sang bảng **"Phạm vi mở rộng giai đoạn sau (Out-of-Scope / Future Roadmap)"** đồng nhất trên Bản cam kết Bước 3 (kèm Phụ lục Change Log), `FocusFlow_PhamVi.md`, `srs-v1.3.md` và `use-case-specifications.md` — vừa giữ tỉ lệ hoàn thành chức năng cam kết đạt **100% (TC2.2 Mức 5)**, vừa tránh gãy code phút chót.
   - **Đồng bộ `specs/001-multi-gateway-billing/`:** Sửa `spec.md` khớp chế độ Sandbox / `FREE_BETA` đúng phạm vi đề tài, sửa `TIER_DOWNGRADE_EDF` khớp enum `schema.sql`, và trích xuất thành **`docs/decisions/ADR-011-multi-gateway-billing-and-notifications.md`**.
   - **Sửa sạch `ADR-008` (`AES-128-CBC + HMAC-SHA256`), `C4` (`Calendar Sync` thuộc `account`, 5 containers), `AGENTS.md` và `.agents/skills/*`** (thống nhất 36 bảng miền, 18 FE slices, xóa các đường dẫn chết ở `srs-trace/SKILL.md`).
   - **Hoàn thiện 100% tiêu chí SRS/UC của TC2.1 Mức 5:** Bổ sung mục `Acceptance Criteria` (Given/When/Then) cho đủ **47/47 Use Cases**, bổ sung `Luồng ngoại lệ` cho 20 FR còn thiếu, khôi phục ánh xạ `UC-15`, sửa 13 anchor TOC chết, và render lại `FocusFlow_Use_Case_Specifications.docx` sạch 86 lỗi LaTeX.
   - Chạy script đổi toàn bộ **`684` link `file:///Users/vuthang/...`** trên 33 file `.md` sang đường dẫn tương đối chuẩn GitHub và cập nhật `README.md` chạy mượt ngay với chế độ `LLM_PROVIDER=mock`.
3. **Bổ sung Đúng & Đủ Bộ Sơ đồ Thiết kế Khớp 100% Code cho TC2.1 Mức 5 (`WP-08` + `NEW-05`):**
   - Đảm bảo đủ **6 loại sơ đồ chuẩn hóa** khớp 100% tên class/bảng/endpoint thực tế:
     1. **Mô hình quy trình nghiệp vụ (Swimlane / Activity Diagrams — `NEW-05`):** 3 quy trình cốt lõi (*Onboarding → AI Roadmap → 3-Tier Gate → Apply*, *Pomodoro Session → Active Recall Takeaway*, *Overdue Sweeper & Recovery*).
     2. **C4 Context & Container/Component Diagrams** (cập nhật 5 services, 4 Bounded Contexts đúng vị trí Calendar & Billing).
     3. **ERD & Domain Class Diagram** (đủ 36 bảng / domain entities, thêm `Notification`, chuyển `PasswordResetToken` sang chú thích Redis key).
     4. **Sequence Diagrams (5 luồng chính):** Auth JWT HttpOnly + Refresh Rotation; 2-Stage Multi-Wave SSE + Quota `RESERVE/COMMIT/RELEASE`; Pomodoro Heartbeat + Complete Session; Payment Webhook Idempotency; Transactional Outbox Relay.
     5. **State Machine Diagrams (4 thực thể lõi):** `Roadmap`, `Task`, `StudySession`, `ScheduleProposal` (giữ kèm 2 sơ đồ `workflow_runs` & `PaymentTransaction` sẵn có).
     6. **UML Deployment Diagram:** Thể hiện rõ kiến trúc triển khai thực tế (Browser → Cloudflare/Nginx Reverse Proxy → Frontend Container / Backend Supervisord [Uvicorn + Taskiq Worker + Taskiq Scheduler] → PostgreSQL 16 pgvector + Redis 7 + External APIs).

---

### Nhóm Giải pháp 5 — Hồ sơ Minh chứng Mục 8, Thực nghiệm Người dùng, Luận văn & Bảo vệ (`Sprint 1–4 Song song`)

1. **Gỡ toàn bộ Gate Quản trị & AI (`G1, G2, G3, TC2.3, TC6`):**
   - **Hồ sơ STT 1, 2, 3 (`G1, G2`):** Hoàn thiện Phiếu đăng ký đề tài, Bảng phân công chi tiết 2 thành viên, Bản cam kết sản phẩm cuối cùng + 5 KPI kèm Phụ lục Nhật ký Thay đổi Thiết kế (giải trình rõ lý do chuyển Next.js → Angular 21 + PrimeNG, Celery → Taskiq, mở rộng 36 bảng) và Sổ theo dõi tiến độ tuần sạch lỗi ngày tháng để trình **ThS. Vũ Đình Bảo** ký xác nhận đầy đủ.
   - **Hồ sơ STT 5 — `docs/ai-usage-log.md` (`G3 → TC2.3 Mức 5`):** Lập Nhật ký sử dụng AI truy vết theo đúng chuỗi commit thực tế (`29/09 → 01/12`), chỉ rõ công cụ, prompt mẫu, phạm vi AI sinh vs sinh viên thiết kế/kiểm chứng, quy trình 6 cổng kiểm soát tự động (`ruff`, `mypy`, `lint-imports`, `PromptSanitizer`, `check-api-contract`, `ai_evals`), và phân tích sâu **≥ 6 lỗi/ảo giác thật của AI đã phát hiện & sửa** (kèm mã commit sửa lỗi: `BUG-W4-01`, `BUG-W4-02`, `BUG-W4-03`, lỗi `Fernet = AES-256-GCM`, 4 lỗi trích dẫn `RFC 5545`/`Science`, lỗi `DeferBlock` FE test).
   - **Hồ sơ STT 8 — `docs/testing/TEST-PLAN.md` & `DEFECT-LOG.md` (`TC2.5 Mức 5`):** Tổng hợp Kế hoạch kiểm thử 5 tầng, bảng truy vết `Test Suite ↔ Acceptance Criteria`, báo cáo coverage BE (`~77%`, `domain 91,6%`) + FE, và sổ theo dõi vòng đời lỗi (ghi nhận toàn bộ các bug phát hiện qua UAT nội bộ & đợt audit này cùng commit đã đóng).
   - **Hồ sơ STT 12 — Minh bạch Thực nghiệm `TC6` (`RISK-W6-01`):** Giải thích trung thực local gateway trong lúc phát triển, đồng thời chạy lại **1 bộ benchmark đối chứng trực tiếp trên Google Gemini API chính thức (`gemini-2.5-flash`)** với biểu giá công khai thống nhất để số liệu trong Tiểu luận và `TC6` có tính khả lập khoa học 100%.
2. **Khảo sát Thực tiễn (`TC1`) & Thực nghiệm Người dùng Thật 2 Vòng (`TC2.7 — Gỡ Gate G7`):**
   - **Cho TC1:** Thực hiện phỏng vấn sâu `≥ 3` bên liên quan thực tế (cố vấn học tập/giảng viên + sinh viên tự học dài hạn) **và/hoặc** thu thập `≥ 30` phiếu khảo sát nhu cầu đầu vào có file CSV dữ liệu gốc ẩn danh + biên bản tổng hợp.
   - **Cho TC2.7 (trên URL Staging HTTPS thật):** Tổ chức thực nghiệm với **`N ≥ 10` người dùng thực thuộc nhóm mục tiêu (không chỉ bạn cùng lớp)** theo kịch bản 5 tác vụ chuẩn:
     - *Vòng 1 (`n = 5` người):* Đo Task Success Rate (TSR), thời gian hoàn thành và điểm SUS → ghi nhận góp ý UX → thực hiện commit cải tiến giao diện thực tế.
     - *Vòng 2 (`n ≥ 5–10` người):* Đo lại sau cải tiến để có **bảng so sánh định lượng Trước – Sau** (mục tiêu TSR `≥ 90%`, SUS `≥ 80`), lưu đầy đủ danh sách người tham gia ẩn danh và phiếu thu thập (**Hồ sơ STT 10**).
3. **Biên tập Tiểu luận Hoàn chỉnh (`TC4`) & Chuẩn bị Bảo vệ Đôi (`TC3, TC5`):**
   - **Hồ sơ STT 11 (`TC4 Mức 5`):** Hợp nhất thành 1 cuốn Tiểu luận chuyên ngành hoàn chỉnh (Đặt vấn đề → Cơ sở lý thuyết SRL & Hexagonal/AI Harness → Phân tích & Thiết kế → Hiện thực & Kiểm thử/CI-CD → Thực nghiệm AI & Người dùng + Bàn luận → Kết luận); sửa sạch 4 lỗi trích dẫn ảo giác (`Desruisseaux` cho RFC 5545, DOI `10.1126/science.aav7958`, số liệu SO 2023 & Mark et al. CHI '05), thống nhất 1 chuẩn IEEE duy nhất có đánh dấu `≥ 5` tài liệu ngoại ngữ chất lượng, kiểm tra 100% đánh số Hình/Bảng, sửa lỗi dính chữ `.docx` và chạy kiểm tra trùng lặp đạt **`≤ 20%`**.
   - **Cân bằng vai trò & Diễn tập Vấn đáp Bước 6.1–6.2 (`TC3, TC5, V0`):** Mọi thay đổi từ Sprint 1 đến Sprint 4 phải đi qua **Pull Request có review chéo giữa Vũ Toàn Thắng và Phan Đình Duẩn** (nâng tỉ lệ PR review cho TC2.4 và tăng dấu ấn đóng góp thực chất của SV2 trên Git). Cả hai thành viên cùng diễn tập bấm giờ trả lời trong `≤ 3 phút` theo cấu trúc 4 câu hỏi của Mục 6.2 Rubric (*Làm gì? Vì sao có mặt? Tham số/thư viện từ đâu? Bỏ đi ảnh hưởng gì?*) trên cả mã nguồn cốt lõi lẫn toàn bộ các điểm nóng đã xử lý.

---

### Bảng Phân bổ Lộ trình Thực thi Đề xuất (4 Sprint Song song — Tối ưu Đường găng cho 2 Thành viên)

| Sprint | Luồng Kỹ thuật & Hạ tầng (Chủ trì: SV1, Review: SV2) | Luồng Hồ sơ, Thực nghiệm & Tiểu luận (Chủ trì: SV2, Review: SV1) | Cổng nghiệm thu đầu ra (Exit Criteria) |
|---|---|---|---|
| **Sprint 1**<br>*(Khẩn cấp — Mở khóa an toàn & Xanh CI)* | • Rotate `GOCSPX...`, xóa Fernet key `docker-compose.yml:112`, đồng nhất `GOOGLE_CLIENT_ID`, scrub Git history, thêm `gitleaks`.<br>• Xóa `.agents/rules/rule.md`, `scratch/*.py`, `grant_unlimited_quota.py`, dọn 13 file `D`.<br>• Vá `BUG-W4-01..06`, refactor `presentation/tasks.py` về Use Case, sửa xanh 5 Vitest FE + `≥ 95%` BE branch-cov. | • Tập hợp & hoàn thiện Hồ sơ STT 1, 2, 3 (Phiếu ĐK, Sổ tiến độ 13+ tuần sạch lỗi ngày, Bản cam kết + 5 KPI + Change Log) xin chữ ký GVHD.<br>• Lập `docs/ai-usage-log.md` (Hồ sơ STT 5).<br>• Phát phiếu khảo sát nhu cầu TC1 (`≥ 30` phiếu + `≥ 3` phỏng vấn). | **0 secret leak**, working tree sạch, **100% test BE+FE xanh**, gỡ xong **G1, G2, G3**. |
| **Sprint 2**<br>*(Staging, CI/CD 6 chặng & Đồng bộ DB/UML)* | • Vá `Dockerfile`, `restore_postgres.sh`, `nginx.prod.conf`, `structlog`.<br>• Nâng `.github/workflows/quality.yml` đủ 6 chặng + bật 162 integration tests + FE coverage + deploy tự động lên **Staging HTTPS công khai** + gắn Uptime Kuma/Sentry.<br>• Chạy migration `0018`, dump `schema.sql`, sửa 3 SQL KPI, chạy đối chứng Gemini API thật cho `TC6`. | • Tổ chức **Thực nghiệm người dùng Vòng 1** (`n=5`) trên URL Staging thật.<br>• Đồng bộ 6 tài liệu DB (`data-dictionary.md`, `schema.dbml`, `.puml`), thêm `ADR-011`, sửa `ADR-008` & `C4`.<br>• Vẽ mới Swimlane, Deployment, 5 Sequence & 4 State Machine Diagrams khớp 100% code. | **Staging HTTPS live**, pipeline 6 chặng xanh (**gỡ G6**), sơ đồ khớp code **100%**. |
| **Sprint 3**<br>*(Vòng 2 UAT, SRS/UC 100% AC & Hoàn tất Hồ sơ Test)* | • Commit cải tiến UX từ phản hồi Vòng 1 qua PR có review chéo; dọn sạch 68 mã `FR/UC/BUSR/OS` trên UI; sửa `684` link `file:///` & `README.md` + `seed_evaluation_demo.py`.<br>• Cài `@axe-core/playwright` kiểm A11y; xuất đủ báo cáo coverage BE+FE, `gitleaks`, Tech Debt Register (**Hồ sơ STT 7, 8**). | • Tổ chức **Thực nghiệm người dùng Vòng 2** (`N ≥ 10` luỹ kế, đo lại Trước–Sau đạt TSR `≥ 90%`, SUS `≥ 80` → **Hồ sơ STT 10, gỡ G7**).<br>• Hoàn tất hiệu đính `srs-v1.3.md` + bổ sung **47/47 UC Acceptance Criteria** + xuất `.docx` sạch LaTeX (**Hồ sơ STT 6**).<br>• Biên tập bản thảo hoàn chỉnh cuốn **Tiểu luận chuyên ngành** (sửa sạch 4 trích dẫn ảo giác). | Đủ **11/12 Hồ sơ Mục 8**, gỡ toàn bộ Gate **G1–G9**, đạt ngưỡng Mức 5 cho `TC1`, `TC2.1..2.7`, `TC6`. |
| **Sprint 4**<br>*(Kiểm tra Đạo văn, Slide & Diễn tập Bảo vệ)* | • Kiểm tra lần cuối quyền truy cập GitHub cho Hội đồng (**G8**), tích lũy đủ `≥ 10` lần auto-deploy xanh trên CI/CD, đóng băng nhánh release bảo vệ & kiểm tra dữ liệu demo live trên Staging. | • Chạy phần mềm kiểm tra trùng lặp Tiểu luận đạt **`≤ 20%`** + rà soát 0 lỗi chính tả/định dạng (**Hồ sơ STT 11 — TC4 Mức 5**).<br>• Thiết kế Slide trực quan + Demo Script canh giờ `±5%` (**TC3 Mức 5**) & cùng SV1 diễn tập chéo bộ câu hỏi ngẫu nhiên Bước 6.2 (**TC5 Mức 5 & V0**). | Sẵn sàng bảo vệ ở ngưỡng **88,25 – 95,25 / 100 điểm** với rủi ro đạo văn **V0**. |
