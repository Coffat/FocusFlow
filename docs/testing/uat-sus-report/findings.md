# Tổng Hợp Phát Hiện Khả Dụng, Lỗi Hệ Thống/AI & Trạng Thái Khắc Phục — Vòng 1 (`findings.md`)

> Tổng hợp từ kết quả quan sát Vòng 1 ([results-metrics.csv](file:///Users/vuthang/Documents/FocusFlow/docs/testing/uat-sus-report/results-metrics.csv)), phản hồi mở Google Form (`Đánh giá trải nghiệm sử dụng FocusFlow — Vòng 1.csv`, `P01`–`P10`, `19/12/2026`), rà soát mã nguồn `backend/src/` + `frontend/src/`, đối chiếu [defect-log.md](file:///Users/vuthang/Documents/FocusFlow/docs/testing/defect-log.md), kết quả thực nghiệm 5 lớp `EXP-19` ([exp_19_five_layer_eval_report.md](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/exp_19_five_layer_eval_report.md)) và đợt kiểm chứng thực tế trên staging `https://focusflow.coftech.dev` ngày `16/12/2026` và `19/12/2026`.

---

## 1. Phát hiện Mức độ Nghiêm trọng Cao (Major: `M-01` – `M-07`)

### M-01 · Nhiễu tài liệu IT cho mục tiêu phi-IT trong AI Resource Discovery *(AI Output Quality — **ĐÃ SỬA**)*
- **Bằng chứng Vòng 1 & kiểm chứng:** Phản ánh của `P04` (ôn JLPT N3 gặp liên kết lập trình không liên quan tiếng Nhật), thực nghiệm `EXP-19` (`B2.4 = 1.82/5`), và tái hiện trực tiếp trên `https://focusflow.coftech.dev` ngày `16/12/2026` (mục tiêu kế toán quản trị trả về `6/6` link lập trình từ `realpython.com` và `postgresqltutorial.com`).
- **Nguyên nhân gốc:** `KNOWN_CATALOG_DOMAINS` tại [learning_resource_discovery.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/learning_resource_discovery.py) ban đầu chỉ phủ CNTT và tiếng Anh nên với mục tiêu phi-IT, `infer_domain_context()` trả về tập rỗng và bỏ qua bộ lọc chéo ngành. Đồng thời, nhánh Tier 2 Grounded Resource Search fallback sang proxy không hỗ trợ grounding khi thiếu cấu hình provider tìm kiếm chuyên biệt.
- **Khắc phục & xác minh (`18–19/12/2026`):** Commit `629c9c4` bổ sung bộ lọc chặn rò rỉ tài liệu IT chéo miền, mở rộng danh mục học liệu phi-IT và `746` dòng regression test; commit `0c01b2c` bổ sung chuỗi tìm kiếm Tier-2 (`Tavily → Exa → SearXNG → Gemini`). Kiểm chứng lại trên staging ngày `19/12/2026` với mục tiêu kế toán: **`40/40`** liên kết thuộc đúng miền kế toán/tài chính (`accountingcoach.com`, `corporatefinanceinstitute.com`, `ifrs.org`, `investopedia.com`, `mof.gov.vn`, `vbpl.vn`), **`0`** link IT.

### M-02 · Ép cứng ngôn ngữ tiếng Việt bất kể ngôn ngữ mục tiêu *(AI Language Drift — **CÒN MỞ**)*
- **Vị trí xác minh:** [roadmap_skills.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/roadmap_skills.py#L71-L72), [planning_dtos.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/dtos/planning_dtos.py#L141), [prompts.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/evaluation/application/prompts.py#L51).
- **Nguyên nhân gốc:** System prompt và mô tả JSON schema ép `"bằng tiếng Việt"` / `"100% tiếng Việt"`, chưa có nhánh `output_language` theo ngôn ngữ mục tiêu (`EXP-19`: 100% EN→VI drift trên `279/279` tasks; xác minh lại trên staging ngày `19/12/2026` với mục tiêu tiếng Anh vẫn trả `3/3` câu hỏi làm rõ và `6/6` cột mốc bằng tiếng Việt).
- **Khuyến nghị cho Vòng 2:** Tách tham số `output_language` trong Context Builder và Prompt Registry theo ngôn ngữ mục tiêu/tùy chọn người học.

### M-03 · Vỡ layout ngang ở kích thước Tablet `768px` (`DEF-QA-008`) *(Responsive UI — **ĐÃ SỬA**)*
- **Bằng chứng Vòng 1:** Ghi nhận trực tiếp ở `P03`, `P07`, `P10` (`TSR 768px = 86.7%`, `10` lỗi, SUS trung bình `75.83` — thấp nhất trong 3 viewport; `P10` thất bại T5 vì tràn ngang bản nháp `AI_RECOVERY` nên hết giờ trước khi bấm Apply).
- **Nguyên nhân gốc:** Các grid/table container trên `/roadmaps`, `/workspace`, `/schedule` và `/analytics` bị tràn ngang (`scrollWidth 884–885px > 768px`), đối chiếu [defect-log.md](file:///Users/vuthang/Documents/FocusFlow/docs/testing/defect-log.md#L52).
- **Khắc phục & xác minh (`19/12/2026`):** Kiểm chứng bằng Playwright headless trên cả local và staging xác nhận `scrollWidth <= innerWidth` (`0px` tràn ngang trang) trên cả `9/9` route tại `1280px` (`1265/1280`), `768px` (`753/768`) và `375px` (`360/375`); lưới `/schedule` cuộn gọn trong container riêng.

### M-04 · Thiếu liên kết Thời gian rảnh trên thanh điều hướng chính & menu Mobile *(T1 Discoverability — **CÒN MỞ**)*
- **Bằng chứng Vòng 1:** `P02` và `P09` gặp `errors = 1` ở T1 trên mobile `375px` và cùng phản ánh trong Google Form rằng mục *Thời gian rảnh* không nằm trên menu điều hướng điện thoại mà bị giấu trong menu tài khoản.
- **Vị trí xác minh:** `frontend/src/app/layout/main-layout/app-navbar/app-navbar.component.ts` & `.html`. Trên desktop vẫn vào `/availability` qua dropdown avatar góc phải, nhưng mục này vắng mặt ở thanh điều hướng chính và menu trượt dọc `< 1024px`.
- **Khuyến nghị cho Vòng 2:** Đưa liên kết *Thời gian rảnh* ra trực tiếp menu mobile và bổ sung CTA rõ ràng trên Dashboard cho người dùng mới.

### M-05 · Luồng Tạm dừng / Khôi phục phân tán, thiếu nút Pause ở trang chi tiết lộ trình *(T5 Flow — **CÒN MỞ**)*
- **Bằng chứng Vòng 1:** `P09` thất bại T5 (quá mốc 6 phút, `2` lỗi) vì mở trang chi tiết `/roadmaps/:id` trên `375px` nhưng không tìm thấy nút *Tạm dừng lộ trình* trong menu hành động; `P02` cũng lúng túng tìm nút điều chỉnh lịch (`errors = 1`).
- **Vị trí xác minh:** [roadmap-page.component.html](file:///Users/vuthang/Documents/FocusFlow/frontend/src/app/features/roadmaps/components/roadmap-page/roadmap-page.component.html#L30-L53) — nút Tạm dừng chỉ có trên card ở `/roadmaps` và drawer *Thích ứng* ở `/schedule`, còn trang chi tiết `/roadmaps/:id` chỉ có nút `"Lưu trữ lộ trình"` (xác minh còn mở ngày `19/12/2026`).
- **Khuyến nghị cho Vòng 2:** Bổ sung hành động *Tạm dừng lộ trình* ngay tại trang chi tiết `/roadmaps/:id` để thống nhất ở mọi điểm vào.

### M-06 · Xung đột phiên ngắn `< 30 phút` với rule `AI_BLOCK_MIN_MINUTES = 30` (`DEF-T06`) *(AI Scheduling — **CÒN MỞ MỘT PHẦN**)*
- **Vị trí xác minh:** [planning_dtos.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/dtos/planning_dtos.py#L392-L397), [spatio_temporal_engine.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/domain/services/spatio_temporal_engine.py#L365), [milestone_scoped_decomposer.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/milestone_scoped_decomposer.py#L2587).
- **Hiện tượng & xác minh (`19/12/2026`):** API `PUT /api/v1/availabilities/me` chấp nhận `min_session_minutes = 25` (`200 OK`), nhưng `<select>` trên `/availability` chỉ có các mốc `15, 30, 45, 60, 90, 120` nên hiển thị trống khi CSDL lưu `25`; đồng thời một số nhánh lập lịch có ràng buộc tối thiểu `30` phút và Tier-4 fallback (`S_hard`) bỏ qua `max_consecutive_study_days` (`EXP-19`: 13 ngày liên tiếp).
- **Khuyến nghị cho Vòng 2:** Đồng bộ danh sách lựa chọn UI với biên domain (`25` phút cho Pomodoro), thống nhất rule tối thiểu giữa DTO và engine, và siết `max_consecutive_study_days` ở Tier-4 fallback.

### M-07 · Độ trễ AI Planning (`DEF-T05`) & Monthly Review fallback quá nhạy *(AI Reliability — **ỔN ĐỊNH LUỒNG ĐƠN / CÒN MỞ TẢI ĐỒNG THỜI**)*
- **Vị trí xác minh:** [litellm_adapter.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/shared_kernel/infrastructure/external_ai/litellm_adapter.py#L763), [periodic_review.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/evaluation/application/use_cases/periodic_review.py#L466-L487), [review_insights.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/evaluation/domain/services/review_insights.py#L203-L217).
- **Hiện tượng & xác minh (`16 & 19/12/2026`):**
  - Trong `EXP-19`, `p95` sinh lộ trình đạt `70.09s` (vượt `ai_sse_pipeline_timeout_seconds = 55.0s`) và các call site planning truyền `max_retries = 0`. Đo trực tiếp luồng đơn trên staging ngày `16/12` và `19/12/2026` cho kết quả ổn định dưới ngưỡng timeout (`Clarify 7.23s–9.31s`, `Milestones SSE 16.69s–20.63s`, `Proposal SSE 16.54s–17.97s`), nhưng chưa đo `p95` tải đồng thời thực tế.
  - Monthly Review chưa nạp đủ chỉ số từng tuần con vào `allowed_numbers` khiến `QuantitativeFaithfulnessValidator` fallback quá nhạy (`38.5%` trong `EXP-19`).

---

## 2. Phát hiện Mức độ Nhẹ / Trung bình (Minor: `m-01` – `m-06`)

### m-01 · Dialog Đề xuất Lịch (Bước 4 Wizard) thiếu nhãn `Bản nháp (DRAFT)` nổi bật *(**ĐÃ SỬA**)*
- **Bằng chứng Vòng 1:** `P01`, `P05` (mất > 6 phút rà lại) và `P10` phản ánh tiêu đề Bước 4 chưa làm nổi bật trạng thái *Bản nháp*.
- **Xác minh (`19/12/2026`):** `/roadmaps/:id?step=4` đã hiển thị rõ nhãn `"Bản nháp lịch học"` cạnh nút `"Áp dụng lịch"`, không tự áp dụng (`0` task chính thức trước khi người học bấm Apply).

### m-02 · Thuật ngữ giao diện còn pha trộn Anh–Việt & dịch sát nghĩa *(**CÒN MỞ**)*
- **Bằng chứng Vòng 1:** `P06` góp ý `"Cấu Hình Thời Gian Rảnh Lai"` (dịch thô từ *Hybrid*) đọc gượng; `P09` khựng trước nhãn pha trộn Anh–Việt (`"Roadmap Hub"`, `"Hàng đợi Task"`, `"Vào học (Pomodoro Timer)"`); `P10` đề xuất thêm hướng dẫn nhanh 3 bước cho người mới và `P08` đề xuất mở thẳng khung *Takeaway* kèm hướng dẫn 1 dòng khi bấm dừng phiên sớm.
- **Vị trí xác minh:** [availability-config.component.html](file:///Users/vuthang/Documents/FocusFlow/frontend/src/app/features/settings/components/availability-config/availability-config.component.html#L12) và thanh điều hướng chính.

### m-03 · Nút `"Sử dụng khóa khôi phục dự phòng"` trên màn hình OTP chưa có luồng nhập thực tế *(**CÒN MỞ**)*
- **Vị trí xác minh:** [otp-validation.component.html](file:///Users/vuthang/Documents/FocusFlow/frontend/src/app/features/auth/otp-validation/otp-validation.component.html#L53-L60) — hiện chỉ hiển thị thông báo tĩnh thay vì biểu mẫu nhập khóa khôi phục.

### m-04 · Các lỗ hổng validation biên Backend (`DEF-QA-003`..`007`) *(**1/5 ĐÃ SỬA, 4/5 CÒN MỞ**)*
- **Vị trí xác minh:** [task.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/execution/domain/models/task.py#L163-L169), [roadmap_management_use_cases.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/use_cases/roadmap_management_use_cases.py#L181-L232), [defect-log.md](file:///Users/vuthang/Documents/FocusFlow/docs/testing/defect-log.md#L47-L51).
- **Trạng thái (`19/12/2026`):** `DEF-QA-005` (`10` phút manual proposal) **đã sửa** (`422 MANUAL_TASK_DURATION_OUT_OF_BOUNDS`). Còn mở 4 mục: `DEF-QA-003` (`full_name` toàn khoảng trắng → `200`), `DEF-QA-004` (`quota_hours: 12.05` → `200`), `DEF-QA-006` (`PATCH` roadmap `ARCHIVED` → `200`), `DEF-QA-007` (gọi lặp `/tasks/{id}/complete` ghi đè `completed_at`).

### m-05 · Nhánh adapter Non-Gemini bỏ qua `tools`, `thinking_level` và `retries` *(**CÒN MỞ**)*
- **Vị trí xác minh:** [litellm_adapter.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/shared_kernel/infrastructure/external_ai/litellm_adapter.py#L1505-L1723) — khi chuyển sang provider khác `gemini`, `generate_structured` đặt `retries = 0` và bỏ qua `llm_fallback_models`, `tools`, `thinking_level` cùng schema repair.

### m-06 · Thiếu `aria-hidden="true"` ở một số icon Material Symbols *(Accessibility — **CÒN MỞ**)*
- **Vị trí xác minh (`19/12/2026`):** `check_circle` và `layers` trong `milestone-tree` và dialog `grill-me` đã có `aria-hidden="true"`, nhưng các icon `vpn_key`, `compare_arrows`, `rocket_launch` và một vị trí `check_circle` tại [roadmap-page.component.html](file:///Users/vuthang/Documents/FocusFlow/frontend/src/app/features/roadmaps/components/roadmap-page/roadmap-page.component.html#L712) vẫn thiếu `aria-hidden="true"`, khiến tên ligature lọt vào accessible text của nút.

*(Ghi chú bổ sung: Lỗi thời lượng task sinh ra bị lẻ như `61m`, `76m`, `82m` phát hiện ngày `16/12/2026` khi nhân `estimation_bias_factor` đã được sửa ở commit `0c01b2c` và kiểm chứng ngày `19/12/2026`: `26/26` task sinh mới đều tròn bội số `5` phút.)*

---

## 3. Bảng Tổng Hợp Trạng Thái Khắc Phục & Kiểm Chứng (`19/12/2026`)

Kiểm chứng trực tiếp trên staging `https://focusflow.coftech.dev` (`sha-db36385051d5`, `alembic_version = 0024_ai_provider_cfg_trigger`, `GET /api/health` trả `200 OK`) và môi trường local ngày `19/12/2026`, giữ nguyên toàn vẹn dữ liệu cửa sổ `10–17/12/2026` của `U01`–`U10` ([staging-kpi-rows-check.csv](file:///Users/vuthang/Documents/FocusFlow/docs/testing/uat-sus-report/staging-kpi-rows-check.csv)).

| Mã | Mức độ | Vấn đề | Trạng thái (`19/12/2026`) | Bằng chứng kiểm chứng / Commit |
|---|---|---|---|---|
| **M-01** | Major | Nhiễu tài liệu IT cho mục tiêu phi-IT | **ĐÃ SỬA** | Commits `629c9c4`, `0c01b2c`; staging trả `40/40` link đúng miền kế toán/tài chính, `0` link IT |
| **M-03** | Major | Tràn ngang Tablet `768px` (`DEF-QA-008`) | **ĐÃ SỬA** | `scrollWidth <= innerWidth` trên `9/9` route ở `1280px`, `768px`, `375px` |
| **m-01** | Minor | Thiếu nhãn `Bản nháp` ở Bước 4 | **ĐÃ SỬA** | Hiển thị `"Bản nháp lịch học"` cạnh `"Áp dụng lịch"`, không auto-apply |
| *(Bổ sung)* | Minor | Thời lượng task lẻ (`61m`, `76m`, `82m`) | **ĐÃ SỬA** | Commit `0c01b2c`; `26/26` task sinh mới tròn bội số `5` phút |
| **m-04** | Minor | 5 lỗ hổng validation biên (`DEF-QA-003`..`007`) | **1/5 ĐÃ SỬA, 4/5 CÒN MỞ** | `DEF-QA-005` đã trả `422`; còn mở `DEF-QA-003, 004, 006, 007` |
| **M-07** | Major | Độ trễ AI Planning & Monthly Review fallback | **ỔN ĐỊNH LUỒNG ĐƠN / CÒN MỞ** | Staging luồng đơn `7.23s–20.63s < 55s`; còn mở đo `p95` tải đồng thời & Monthly Review `allowed_numbers` |
| **M-06** | Major | Xung đột `min_session_minutes = 25` & Tier-4 streak | **CÒN MỞ MỘT PHẦN** | API nhận `25`, nhưng `<select>` UI thiếu mốc `25` phút; còn rà soát Tier-4 `max_consecutive_study_days` |
| **M-02** | Major | Ép tiếng Việt cho mục tiêu tiếng Anh | **CÒN MỞ** | Mục tiêu tiếng Anh trên staging vẫn trả `3/3` câu hỏi & `6/6` cột mốc tiếng Việt |
| **M-04** | Major | Thiếu `/availability` ở thanh điều hướng & menu mobile | **CÒN MỞ** | Chưa có liên kết trực tiếp trong menu trượt `< 1024px` |
| **M-05** | Major | Thiếu nút *Tạm dừng* trên `/roadmaps/:id` | **CÒN MỞ** | Trang chi tiết chỉ có `"Lưu trữ lộ trình"`, chưa có `"Tạm dừng lộ trình"` |
| **m-02** | Minor | Pha trộn Anh–Việt, dịch sát nghĩa & UX Takeaway dừng sớm | **CÒN MỞ** | Còn `"Cấu Hình Thời Gian Rảnh Lai"`, `"Roadmap Hub"`, `"Hàng đợi Task"` |
| **m-03** | Minor | Nút khóa khôi phục dự phòng OTP chưa hoạt động | **CÒN MỞ** | `/verify-otp` vẫn hiển thị nút thông báo tĩnh |
| **m-05** | Minor | Adapter Non-Gemini bỏ qua `tools`/`retries` | **CÒN MỞ** | Chưa triển khai đầy đủ cho nhánh ngoài Gemini |
| **m-06** | Minor | Thiếu `aria-hidden="true"` ở vài icon Material Symbols | **CÒN MỞ** | Còn ở `vpn_key`, `compare_arrows`, `rocket_launch` và 1 vị trí `check_circle` |

---

## 4. Hạng mục ưu tiên đưa vào Vòng 2 (chưa thực hiện)

Trước khi triển khai đánh giá người dùng Vòng 2 (nhóm người tham gia mới theo [protocol.md](file:///Users/vuthang/Documents/FocusFlow/docs/testing/usability/protocol.md)), nhóm ưu tiên hoàn tất các hạng mục còn mở có tác động lớn nhất tới TSR T5 và SUS (`Q2`, `Q6`, `Q10`):

1. **Điều hướng & thao tác cốt lõi (`M-04`, `M-05`):** Bổ sung liên kết *Thời gian rảnh* trong menu mobile và nút *Tạm dừng lộ trình* ngay trong trang chi tiết `/roadmaps/:id`.
2. **Nhất quán thuật ngữ & trải nghiệm người mới (`m-02`, `M-06`):** Việt hóa tự nhiên các nhãn còn pha trộn, thêm mốc `25` phút vào `<select>` thời lượng tối thiểu, mở thẳng khung *Takeaway* kèm gợi ý 1 dòng khi dừng phiên sớm và bổ sung hướng dẫn nhanh phân biệt Mode A/B.
3. **Độ tin cậy AI, validation & a11y (`M-02`, `M-07`, `m-03`, `m-04`, `m-06`):** Hỗ trợ `output_language` theo ngôn ngữ mục tiêu, nạp đủ số liệu tuần con cho Monthly Review, đóng 4 lỗi validation `DEF-QA-003, 004, 006, 007`, xử lý nút khóa khôi phục OTP và bổ sung `aria-hidden="true"` còn thiếu.
