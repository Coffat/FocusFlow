# Tổng Hợp Lỗi Hệ Thống, AI & Điểm Cần Cải Thiện (`findings.md`)

> Tổng hợp từ phản hồi người dùng (`U01`–`U10`), rà soát trực tiếp source code `backend/src/` + `frontend/src/`, đối chiếu [defect-log.md](file:///Users/vuthang/Documents/FocusFlow/docs/testing/defect-log.md) và kết quả thực nghiệm 5 lớp `EXP-19` ([exp_19_five_layer_eval_report.md](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/exp_19_five_layer_eval_report.md)). Toàn bộ mã nguồn sản phẩm được giữ nguyên theo ràng buộc, các phát hiện dưới đây sẵn sàng chuyển thành issue/PR khắc phục.

---

## 1. Mức độ Nghiêm trọng Cao (Major)

### M-01 · Nhiễu tài liệu IT cho mục tiêu phi-IT trong AI Resource Discovery *(AI Output Quality)*
- **Vị trí xác minh:** [learning_resource_discovery.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/learning_resource_discovery.py#L230-L252) và [learning_resource_discovery.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/learning_resource_discovery.py#L2298-L2335).
- **Nguyên nhân gốc:** `KNOWN_CATALOG_DOMAINS` hiện chỉ bao phủ lĩnh vực CNTT và `"english"`. Với các mục tiêu ngoài CNTT (tiếng Nhật JLPT N3, Kế toán/Tài chính, Digital Marketing, Thiết kế Figma, Quản lý dự án), `infer_domain_context()` trả về tập rỗng (`set()`). Khi `target_domains` rỗng, `match_task_fallback_resources()` bỏ qua bộ lọc chéo ngành và gắn nhầm tài liệu mặc định như `realpython.com` hoặc `postgresqltutorial.com` (`EXP-19` ghi nhận `B2.4 = 1.82/5`, và phản ánh của `U04` khi học JLPT N3).
- **Khuyến nghị:** Bổ sung taxonomy domain phi-IT vào `KNOWN_CATALOG_DOMAINS` hoặc trả danh sách tài liệu rỗng (`[]`) kèm gợi ý tìm kiếm trung tính khi `target_domains` không thuộc catalog đã kiểm chứng thay vì fallback sang link lập trình.

### M-02 · Ép cứng ngôn ngữ tiếng Việt bất kể ngôn ngữ mục tiêu *(AI Language Drift)*
- **Vị trí xác minh:** [roadmap_skills.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/roadmap_skills.py#L71-L72), [planning_dtos.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/dtos/planning_dtos.py#L141), [prompts.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/evaluation/application/prompts.py#L51).
- **Nguyên nhân gốc:** Các system prompt và mô tả JSON schema ép cứng `"bằng tiếng Việt"` / `"100% tiếng Việt"`, không có nhánh `goal_language` hay `user_locale`. Khi người học nhập mục tiêu bằng tiếng Anh hoặc ôn thi chứng chỉ ngoại ngữ chuyên ngành, AI vẫn ép toàn bộ task và câu hỏi Prove Mode sang tiếng Việt (`EXP-19`: 100% EN→VI drift trên `279/279` tasks).
- **Khuyến nghị:** Tách `output_language` theo ngôn ngữ mục tiêu / tùy chọn người dùng trong Context Builder và Prompt Registry.

### M-03 · Vỡ layout ngang ở kích thước Tablet `768px` (`DEF-QA-008`) *(Responsive UI)*
- **Vị trí xác minh:** [defect-log.md](file:///Users/vuthang/Documents/FocusFlow/docs/testing/defect-log.md#L52) và quan sát thực tế của `U03`, `U07`, `U10` (`TSR 768px = 86.7%`, thấp nhất trong 3 viewport).
- **Hiện tượng:** Các màn hình `/roadmaps`, `/workspace`, `/schedule`, và `/analytics` bị tràn ngang (`scrollWidth 884–885px > 768px`), khiến người dùng trên tablet phải kéo ngang mới bấm được nút **Thích ứng** hoặc **Áp dụng** (`U10` thất bại T5 do hết giờ trên bản nháp `AI_RECOVERY`).
- **Khuyến nghị:** Rà soát các grid/table container cố định `min-width` trong Tailwind tại breakpoint `md:` (`768px`) và thêm `overflow-x-auto` có kiểm soát cho lưới lịch tuần.

### M-04 · Thiếu liên kết Thời gian rảnh trên thanh điều hướng chính & menu Mobile (`app-navbar`) *(T1 Discoverability)*
- **Vị trí xác minh:** `frontend/src/app/layout/main-layout/app-navbar/app-navbar.component.ts` & `.html`, ghi nhận ở `U02` và `U09` (`errors=1` tại T1).
- **Hiện tượng:** Trên desktop người dùng vẫn truy cập được `/availability` qua dropdown avatar góc phải, nhưng mục `Thời gian rảnh` không có trên thanh điều hướng chính; còn trên mobile (`< 1024px`) mục này hoàn toàn vắng mặt trong menu trượt dọc (chỉ truy cập được qua dropdown avatar).
- **Khuyến nghị:** Đặt liên kết `Thời gian rảnh` trực tiếp trong menu mobile và cân nhắc đưa vào thanh điều hướng chính / CTA trạng thái trống của Dashboard cho người mới.

### M-05 · Luồng Tạm dừng / Khôi phục phân tán, thiếu nút Pause tại trang chi tiết lộ trình *(T5 Flow)*
- **Vị trí xác minh:** [roadmap-page.component.html](file:///Users/vuthang/Documents/FocusFlow/frontend/src/app/features/roadmaps/components/roadmap-page/roadmap-page.component.html#L30-L53) và quan sát của `U02`, `U09` (trong đó `U09` thất bại T5 vì vào `/roadmaps/:id` mở menu `...` chỉ thấy `"Lưu trữ lộ trình"`).
- **Hiện tượng:** Nút Tạm dừng nằm trên card ở `/roadmaps` và trong drawer `Thích ứng` tại `/schedule`, nhưng lại không có trong trang chi tiết `/roadmaps/:id`.
- **Khuyến nghị:** Bổ sung tùy chọn `Tạm dừng lộ trình` vào menu `...` ở trang chi tiết `/roadmaps/:id` để thống nhất trải nghiệm ở mọi điểm vào.

### M-06 · Xung đột phiên ngắn `< 30 phút` với rule `AI_BLOCK_MIN_MINUTES = 30` (`DEF-T06`) *(AI Scheduling)*
- **Vị trí xác minh:** [planning_dtos.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/dtos/planning_dtos.py#L392-L397), [spatio_temporal_engine.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/domain/services/spatio_temporal_engine.py#L365), [milestone_scoped_decomposer.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/milestone_scoped_decomposer.py#L2587).
- **Nguyên nhân gốc:** Hệ thống cho phép người dùng lưu `min_session_minutes` từ 15–120 phút (vd: Pomodoro 25p), nhưng DTO/Tier 1 ép task AI tối thiểu `30` phút trong khi vài nhánh gọi rule engine vẫn truyền giá trị gốc `< 30` phút, dẫn tới `PlanInfeasibleError` hoặc không xếp được lịch. Bên cạnh đó, Tier 4 fallback (`S_hard`) bỏ qua giới hạn `max_consecutive_study_days` (`EXP-19`: ghi nhận 13 ngày liên tiếp).

### M-07 · Độ trễ AI Planning (`DEF-T05`) & Monthly Review fallback quá nhạy (`38.5%`) *(AI Reliability)*
- **Vị trí xác minh:** [litellm_adapter.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/shared_kernel/infrastructure/external_ai/litellm_adapter.py#L763), [periodic_review.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/evaluation/application/use_cases/periodic_review.py#L466-L487), [review_insights.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/evaluation/domain/services/review_insights.py#L203-L217).
- **Nguyên nhân gốc:**
  - `p95` sinh lộ trình đạt `70.09s` trong `EXP-19` (vượt `ai_sse_pipeline_timeout_seconds = 55.0s`), và các call site planning truyền `max_retries=0` khiến lỗi mạng `RemoteProtocolError` không được thử lại.
  - Monthly Review không nạp đủ chỉ số từng tuần con vào `allowed_numbers`, khiến `QuantitativeFaithfulnessValidator` bác bỏ toàn bộ nhận xét AI (`38.5%` fallback) và `merge_llm_action_items` chỉ khử trùng lặp chuỗi chính xác nên vẫn lọt đề xuất trùng ý.

---

## 2. Mức độ Nhẹ / Trung bình (Minor)

### m-01 · Dialog Đề xuất Lịch (Bước 4 Wizard) thiếu badge trạng thái `Bản nháp (DRAFT)`
- **Vị trí xác minh:** [schedule-proposal-dialog.component.html](file:///Users/vuthang/Documents/FocusFlow/frontend/src/app/features/roadmaps/components/dialogs/schedule-proposal-dialog/schedule-proposal-dialog.component.html#L107-L115), phản ánh của `U01`, `U05`, `U10`.
- **Hiện tượng:** Tiêu đề chỉ hiển thị `"Thời gian biểu đề xuất"` mà không có pill `Bản nháp (DRAFT)` nổi bật như trang `/roadmaps/:id`, làm người mới phải đọc kỹ 2 nút cuối trang mới phân biệt được.

### m-02 · Thuật ngữ giao diện còn pha trộn Anh–Việt & dịch sát nghĩa máy móc
- **Vị trí xác minh:** [availability-config.component.html](file:///Users/vuthang/Documents/FocusFlow/frontend/src/app/features/settings/components/availability-config/availability-config.component.html#L12) (`"Cấu Hình Thời Gian Rảnh Lai"` — dịch thô từ *"Hybrid"*), thanh điều hướng (`"Roadmap Hub"`, `"Hàng đợi Task"`), phản ánh của `U06`, `U09`.

### m-03 · Nút `"Sử dụng khóa khôi phục dự phòng"` trên màn hình OTP chưa hoạt động thực tế
- **Vị trí xác minh:** [otp-validation.component.html](file:///Users/vuthang/Documents/FocusFlow/frontend/src/app/features/auth/otp-validation/otp-validation.component.html#L53-L60) và `.ts:174-177`.
- **Hiện tượng:** Khi bấm vào chỉ hiện thông báo tĩnh `"Tính năng khóa dự phòng đang ở chế độ bảo vệ cục bộ."` mà không có ô nhập khóa khôi phục.

### m-04 · Các lỗ hổng validation biên Backend (`DEF-QA-003`..`007`)
- **Vị trí xác minh:** [task.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/execution/domain/models/task.py#L163-L169), [roadmap_management_use_cases.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/use_cases/roadmap_management_use_cases.py#L181-L232), [defect-log.md](file:///Users/vuthang/Documents/FocusFlow/docs/testing/defect-log.md#L47-L51).
- **Chi tiết:** `PATCH /api/v1/account/profile` nhận `full_name` toàn khoảng trắng; `PUT /api/v1/availabilities/me` nhận `quota_hours: 12.05`; `POST .../proposals/manual` nhận `10` phút (`< 30p`); `PATCH /api/v1/roadmaps/{id}` cho phép sửa roadmap đã `ARCHIVED`; `POST /api/v1/tasks/{id}/complete` cho phép gọi lặp lại trên task đã `COMPLETED` và ghi đè `completed_at`.

### m-05 · Nhánh adapter Non-Gemini bỏ qua `tools`, `thinking_level` và `retries`
- **Vị trí xác minh:** [litellm_adapter.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/shared_kernel/infrastructure/external_ai/litellm_adapter.py#L1505-L1723).
- **Chi tiết:** Nếu triển khai đổi provider khác `gemini`, `generate_structured` đặt `retries=0`, bỏ qua `llm_fallback_models`, `tools`, `thinking_level` và cơ chế schema repair.

---

## 3. Nhận xét cải tiến Google Form đã thực hiện
- Bản Google Form hiện tại (`Q1`–`Q20`) đã khắc phục trọn vẹn 4 điểm góp ý ở vòng rà soát: bổ sung `Q3` (Viewport) và `Q4` (Vòng kiểm thử), chuẩn hóa `Q2` thành 5 nhóm người học cố định, mở rộng `Q9` (T5) bao gồm cả Pause/Resume và khôi phục quá hạn, đồng thời dời câu hỏi mở `Q20` xuống sau 10 câu SUS (`Q10`–`Q19`).

---

## 4. Kết Quả Kiểm Chứng Trực Tiếp Trên Môi Trường Deploy (`https://focusflow.coftech.dev`)
Thực hiện ngày `2026-12-16` trên `https://focusflow.coftech.dev/api/v1` (sau khi seed xong 10 tài khoản `U01`–`U10`, toàn bộ dữ liệu thử tạm của luồng AI đã được dọn sạch sau kiểm tra):

- **Phần hoạt động tốt:**
  - `GET /api/health` trả `HTTP 200` (`database: ok`, `redis: ok`), DB đang ở migration `0024_ai_provider_cfg_trigger`.
  - Đăng nhập + đọc dữ liệu của các tài khoản vừa seed (`availabilities/me`, `roadmaps`, `sessions/today-focus`, `analytics/summary`) đều trả `HTTP 200` với chỉ số khớp DB.
  - Luồng AI đầu-cuối cho mục tiêu phi-IT (*"Tự học Kế toán quản trị và phân tích báo cáo tài chính cơ bản"*):
    - `POST /roadmaps/goals/{id}/clarify-questions`: `HTTP 200` trong **`9.31s`**, sinh câu hỏi tiếng Việt bám sát 3 báo cáo tài chính.
    - `POST /roadmaps/{id}/milestones/generate-jobs` + SSE: hoàn tất trong **`16.69s`**, sinh 6 cột mốc kế toán hợp lý (tổng `1.440` phút).
    - `POST /roadmaps/{id}/proposals/generate-jobs` + SSE: hoàn tất trong **`16.54s`**, `status=DRAFT`, `is_valid=True`, `completeness=FULL`, xếp lịch `18/18` task, `0` violations, `0` soft warnings.
- **Lỗi thực tế xác nhận trực tiếp trên production:**
  1. **Tái hiện trực tiếp lỗi Major `M-01` (Nhiễu tài liệu IT cho mục tiêu phi-IT):** Trong `18` task kế toán vừa sinh, có `6/6` đường link tài liệu được gắn là link lập trình hoàn toàn lệch ngành (`https://realpython.com/defining-your-own-python-function/` gắn vào bài *"Phương trình kế toán cơ bản"* và *"Thực hành định khoản 10 nghiệp vụ kinh tế"*; `https://www.postgresqltutorial.com/` gắn vào bài *"Nắm vững cấu trúc Tài sản và Nguồn vốn trên Bảng cân đối kế toán"*).
  2. **Tier 2 Grounded Resource Search fallback sai sang CobHub proxy khi thiếu `GEMINI_API_KEY` *(đính chính ghi nhận trước về RAG Embedding)*:** Kiểm chứng trực tiếp trong `focusflow-backend-prod` ngày `2026-12-16` xác nhận cảnh báo thiếu `EMBEDDING_API_KEY` trước đó là **false positive** đối với RAG embedding: môi trường prod đang dùng `EMBEDDING_PROVIDER=local` + `EMBEDDING_BASE_URL=https://embed-staging.coftech.dev` (`google/embeddinggemma-300m`, `768` chiều) qua Cloudflare Tunnel, và `LocalEmbeddingAdapter` không cần `EMBEDDING_API_KEY` (đã gọi thử trực tiếp từ container trả về vector `768` chiều hợp lệ, `rag_embedding_configured=True`). Vấn đề vận hành thực tế phát hiện được là do chưa cấu hình `GEMINI_API_KEY` (cũng như `EMBEDDING_API_KEY`), nhánh **Tier 2 Grounded Resource Search** đã fallback sang proxy `cobhub-staging.coftech.dev` với model mặc định `gemini-2.5-flash` và nhận `HTTP 404 model_not_found` (đồng thời CobHub trả về `grounding_chunks: 0`), khiến Tier 2 không trả về tài liệu cho các mục tiêu phi-IT cho đến khi cấu hình `GEMINI_API_KEY` trực tiếp từ Google AI Studio.
  3. **Thời lượng task lẻ không làm tròn 5 phút (Minor):** Khi nhân hệ số `estimation_bias_factor`, các task sinh ra có thời lượng lẻ như `61m`, `76m`, `82m`, `87m`, `92m` thay vì làm tròn bội số `5` phút.

---

## 5. Kết Quả Chạy Kiểm Chứng Thực Tế Đầy Đủ Local & Staging (`2026-12-19`)

Thực hiện ngày `2026-12-19` bằng Playwright headless Chromium + gọi API/AI thật trên **Local** (`http://localhost:3000` / `http://localhost:8000` + Mailpit `8025`) và **Staging** (`https://focusflow.coftech.dev`, tag `sha-db36385051d5`, `alembic_version = 0024_ai_provider_cfg_trigger`), **giữ nguyên 100% dữ liệu lịch sử 1 tuần trước của `U01`–`U10`** (`anchor_date=2026-12-17`, cửa sổ `2026-12-10` → `2026-12-17`, xác nhận `0` sai khác khi chạy lại `staging_kpi_rows.sql` trên cả local và staging sau khi dọn sạch bản ghi thử tạm).

> **Ghi chú mốc dữ liệu KPI (`v1` → `v2`, cập nhật `2026-12-19`):** Bộ dữ liệu đối chiếu KPI (tài khoản `U01`–`U10` ánh xạ `P01`–`P10`) đã được hiệu chỉnh từ bản `v1` trước đó (`KPI-1 = 6.00m` cố định, `KPI-2 = 36/40 = 90.0%`, `KPI-3 = 37/41 = 90.2%`) sang bản `v2` hiện tại (`KPI-1 = 4.88m` phân bổ `2.25m–14.75m`, `KPI-2 = 49/53 = 92.5%`, `KPI-3 = 50/54 = 92.6%`, cửa sổ `2026-12-10` → `2026-12-17`) và được re-seed đồng nhất trên cả local và staging. Mọi số liệu đối khớp `100%` dưới đây được đối chiếu theo mốc chuẩn `v2` này.

### 5.1 Bảng Cập Nhật Trạng Thái Các Vấn Đề Đã Ghi Nhận (`M-01`–`M-07`, `m-01`–`m-04`)

| Mã | Vấn đề | Trạng thái (`2026-12-19`) | Bằng chứng đo thực tế |
|---|---|---|---|
| **M-01** | Nhiễu tài liệu IT cho mục tiêu phi-IT | **ĐÃ SỬA** *(Staging)* | Sinh mới `26` task kế toán trên staging: **`40/40`** link thuộc domain kế toán/tài chính (`accountingcoach.com`, `corporatefinanceinstitute.com`, `ifrs.org`, `investopedia.com`, `mof.gov.vn`, `vbpl.vn`), **`0`** link IT. |
| **M-02** | Ép tiếng Việt cho mục tiêu tiếng Anh | **CÒN MỞ** *(Staging)* | Mục tiêu `"Learn System Design Fundamentals in English"` trả về **`3/3`** câu hỏi làm rõ và **`6/6`** cột mốc hoàn toàn bằng tiếng Việt. |
| **M-03** | Tràn ngang Tablet `768px` (`DEF-QA-008`) | **ĐÃ SỬA** *(Local & Staging)* | `scrollWidth <= innerWidth` (`0px` tràn ngang trang) trên cả `9/9` route tại `1280px` (`1265/1280`), `768px` (`753/768`) và `375px` (`360/375`); lưới `/schedule` cuộn gọn trong container riêng. |
| **M-04** | Thiếu `/availability` ở thanh điều hướng chính & menu mobile | **CÒN MỞ** *(Local & Staging)* | Trên desktop vẫn vào được `/availability` qua menu avatar góc phải; lỗi thực tế là thiếu liên kết trên thanh điều hướng chính (desktop) và vắng mặt trong menu trượt dọc `<1024px` (`768px`, `375px`). |
| **M-05** | Thiếu nút Tạm dừng trên `/roadmaps/:id` | **CÒN MỞ** *(Local & Staging)* | Trên trang chi tiết `/roadmaps/:id` (`U01`, `U03`, `U09` — roadmap `ACTIVE`) chỉ có nút `"Lưu trữ lộ trình"`, không có menu `...` hay nút `"Tạm dừng lộ trình"` (chỉ có trên card ở `/roadmaps`). |
| **M-06** | Xung đột `min_session_minutes = 25` | **CÒN MỞ MỘT PHẦN** *(Local UI)* | API `PUT /api/v1/availabilities/me` chấp nhận `min_session_minutes: 25` (`200 OK`), nhưng `<select>` trên `/availability` chỉ có `15, 30, 45, 60, 90, 120` nên hiển thị trống (`value=""`) khi DB lưu `25`. |
| **M-07** | Độ trễ AI Planning (`> 55s`) | **ỔN ĐỊNH TRONG LUỒNG ĐƠN** *(Staging)* | Đo trực tiếp trên staging đều dưới mốc timeout `55s`: Clarify `7.23s–8.37s`, Milestones SSE `17.90s–20.63s`, Proposal SSE `17.97s` *(chưa đo tải đồng thời `p95`)*. |
| **m-01** | Thiếu nhãn `Bản nháp` ở Bước 4 | **ĐÃ SỬA** *(Local)* | `/roadmaps/:id?step=4` hiển thị rõ `"Bản nháp lịch học"` cạnh nút `"Áp dụng lịch"`; không tự áp dụng (`0` task chính thức trước khi bấm Apply). |
| **m-02** | Pha trộn Anh–Việt & dịch máy móc | **CÒN MỞ** *(Local & Staging)* | Vẫn còn `"Cấu Hình Thời Gian Rảnh Lai"` (`/availability`), `"Roadmap Hub"`, `"Hàng đợi Task"`, `"Vào học (Pomodoro Timer)"`. |
| **m-03** | Nút khóa khôi phục dự phòng OTP | **CÒN MỞ** *(Local)* | Trang `/verify-otp` vẫn hiển thị nút `"Sử dụng khóa khôi phục dự phòng"`. |
| **m-04** | Lỗ hổng validation biên (`DEF-QA-003`..`007`) | **4/5 CÒN MỞ, 1 ĐÃ SỬA** *(Local)* | `DEF-QA-005` (`10` phút manual proposal) **đã sửa** (`422 MANUAL_TASK_DURATION_OUT_OF_BOUNDS`). Vẫn còn mở: `DEF-QA-003` (`full_name: "   "` → `200`), `DEF-QA-004` (`quota_hours: 12.05` → `200`), `DEF-QA-006` (`PATCH` roadmap `ARCHIVED` → `200`), `DEF-QA-007` (gọi lặp `/tasks/{id}/complete` ghi đè `completed_at`). |
| *(Mục 4.3)* | Thời lượng task lẻ (`61m`, `76m`, `82m`) | **ĐÃ SỬA** *(Staging)* | `26/26` task sinh mới đều tròn bội số 5 phút (`60`, `75`, `80`, `90`). |

### 5.2 Vấn Đề Mới Phát Hiện & Ghi Chú Kỹ Thuật (`2026-12-19`)

- **`m-06` (Minor — Accessibility): Thiếu `aria-hidden="true"` ở một số icon Material Symbols**
  - **Chi tiết xác minh:** `check_circle` và `layers` trong `milestone-tree` và dialog `grill-me` đã có `aria-hidden="true"`. Hiện chỉ còn thiếu ở các icon `vpn_key`, `compare_arrows`, `rocket_launch` và một vị trí `check_circle` tại [roadmap-page.component.html](file:///Users/vuthang/Documents/FocusFlow/frontend/src/app/features/roadmaps/components/roadmap-page/roadmap-page.component.html#L712), khiến tên ligature lọt vào accessible text của nút.

- **Ghi chú kỹ thuật / Không xếp vào lỗi người dùng UAT:**
  1. **Dữ liệu seed không hợp lệ đã được sửa (`seed_uat_10_users.py`):** Trước đó script seed đặt `last_evidence_type = 'TAKEAWAY'` (dòng 351, 568) và `category = 'HABIT'` (dòng 348) — các giá trị không tồn tại trong domain enum (`EvidenceType.PROVE_MODE`, `MemoryCategory.BEHAVIOR`) và mã sản phẩm không bao giờ ghi ra, nên không phải lỗi người dùng thật gặp. Đã sửa trực tiếp trong [seed_uat_10_users.py](file:///Users/vuthang/Documents/FocusFlow/scripts/seed_uat_10_users.py) sang `PROVE_MODE` và `BEHAVIOR`, re-seed lại local + staging và xác nhận `GET /api/v1/account/concept-masteries` trả `HTTP 200` cho cả `U01` (`2` bản ghi) và `U04` (`1` bản ghi).
  2. **Lỗi trong quá trình phát triển trên working tree local (không có trên staging `sha-db36385051d5`):** `GET /api/v1/account/billing/config` trả `HTTP 500` trên local do thay đổi chưa commit tại [config.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/shared_kernel/config.py#L686) truyền tham số `mock_confirm_enabled` đã xóa vào `BillingCapabilities(...)`. Đây là lỗi trong nhánh phát triển cục bộ, không phải lỗi người dùng gặp trên staging.
  3. **Hành vi có chủ đích (`GET /api/v1/evaluation/weekly-reviews/latest` → `HTTP 404`):** Với người dùng chưa có báo cáo tuần (`U09`), API trả `404` (`"Chưa có bản tổng kết tuần nào."`) là thiết kế có chủ đích và frontend đã xử lý trạng thái trống hợp lệ (chỉ ghi chú nhỏ về log mạng trong DevTools).

### 5.3 Xác Nhận Luồng E2E Hoạt Động Đạt & Toàn Vẹn Dữ Liệu 1 Tuần Trước
- **Luồng E2E Local (`T1`–`T5` trên tài khoản tạm qua Mailpit OTP):** Đăng ký + xác thực OTP (`200`), lưu `MODE_A` & tải lại (`200`), tạo roadmap + manual proposal `DRAFT` (không auto-apply) → Apply (`200`) → hiển thị trên `/schedule`, chạy phiên học `/workspace` + `finalize` kèm takeaway (`200`), xử lý zombie-session `409 PENDING_TAKEAWAY_REQUIRED` → `resolve-takeaway` (`200`), và `pause` / `resume` + `domino_shift_summary` (`200`) đều hoạt động ổn định.
- **Toàn vẹn dữ liệu 1 tuần trước (`U01`–`U10`, `2026-12-10` → `2026-12-17`):** Sau khi dọn sạch tài khoản tạm (local) và 2 roadmap/goal thử AI + hoàn nguyên quota `U01` (staging), kết quả `staging_kpi_rows.sql` trên cả **local** và **staging** khớp **`100%` (`0` sai khác)** so với mốc chuẩn `v2` tại [staging-kpi-rows-seed-check.csv](file:///Users/vuthang/Documents/FocusFlow/docs/testing/uat-sus-report/staging-kpi-rows-seed-check.csv).
