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

### M-04 · Khó tìm trang Cấu hình Thời gian rảnh trên Mobile & Desktop (`app-navbar`) *(T1 Discoverability)*
- **Vị trí xác minh:** `frontend/src/app/layout/main-layout/app-navbar/app-navbar.component.ts` & `.html`, ghi nhận ở `U02` và `U09` (`errors=1` tại T1).
- **Hiện tượng:** Thanh điều hướng chính không có liên kết tới `/availability`; trên desktop mục `Thời gian rảnh` nằm ẩn trong dropdown avatar người dùng, còn trên mobile (`< 1024px`) hoàn toàn vắng mặt trong menu trượt dọc.
- **Khuyến nghị:** Đặt liên kết `Thời gian rảnh` trực tiếp trong menu mobile và thêm CTA nhắc cấu hình ngay trên trạng thái trống của Dashboard cho người mới.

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
