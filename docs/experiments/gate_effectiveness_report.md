# Báo cáo Kiểm chứng Hiệu quả Các Cổng Xác nhận & Kiểm duyệt (Verification & Guardrail Gates)

- **Ngày thực hiện:** 2026-11-27
- **Phạm vi:** Toàn bộ chuỗi cổng kiểm tra/xác nhận trước và trong khi sinh Milestone & Task (`Clarification`, `Prompt Sanitizer / Injection Isolation`, `Preliminary Feasibility`, `Tier 1 Schema`, `Tier 2 Deterministic`, `Coverage Validator`, `Dual Quality Critics + Quality Arbiter`, `Tier 3 Pedagogical Judge`, và xác minh sự tồn tại của `Moderation`).
- **Mã nguồn & dữ liệu liên quan:**
  - Kịch bản ablation & phân tích: [exp_15_gate_ablation.py](file:///Users/vuthang/Documents/FocusFlow/scripts/experiments/exp_15_gate_ablation.py), [exp_15_judge_analyze.py](file:///Users/vuthang/Documents/FocusFlow/scripts/experiments/exp_15_judge_analyze.py)
  - Dữ liệu thô: [pilot.jsonl](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/gate_ablation/pilot.jsonl) (6 lượt), [runs.jsonl](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/gate_ablation/runs.jsonl) (162 lượt), [judge_quality.jsonl](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/gate_ablation/judge_quality.jsonl) (106 lượt chấm mù), [analysis.json](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/gate_ablation/analysis.json), [budget.json](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/gate_ablation/budget.json)
  - Không có bất kỳ chỉnh sửa nào lên mã nguồn sản phẩm.

---

## 0. Kết luận thẳng (Executive Summary)

1. **Các cổng tất định (Deterministic Gates — Tier 1, Tier 2, Coverage, Sanitizer, Preliminary Feasibility) CÓ GIÁ TRỊ RÕ RÀNG và gần như miễn phí:**
   - Khi tắt cổng tất định (`ALL_OFF`), **5.66% (3/53)** đề xuất giao cho người dùng bị **lọt lỗi ràng buộc cứng** (`AI_TASK_DURATION_OUT_OF_BOUNDS`: task 150 phút vượt trần 120 phút ở 3/3 lần lặp `H_E2E_02_EMBEDDED_RUST_RTOS`), và tỉ lệ lệch thứ tự ngày giữa các milestone tăng từ **3.7%** lên **9.3%**.
   - Khi bật cổng tất định (`LLM_OFF`), tỉ lệ lọt lỗi cứng giảm về **0.00% (0/49)** nhờ bắt và tự sửa cục bộ thành công ở **4/54 lượt** (6 lỗi duration + 1 lỗi effort mismatch), với chi phí thêm gần như bằng 0 (**`-$0.0005/run`**, CI95 `[−$0.0016, +$0.0005]`; độ trễ **`+0.38s`**, CI95 `[−1.95s, +2.81s]`). Chi phí biên cho mỗi lỗi cứng chặn & sửa được chỉ **~$0.003–$0.004**.
2. **Các cổng dùng LLM trong pipeline sinh kế hoạch (`Dual Quality Critics`, `Quality Arbiter`, `Tier 3 Pedagogical Judge`) HIỆN TẠI LÀ LÃNG PHÍ TÀI NGUYÊN NẶNG NỀ:**
   - Tiêu tốn **+5.00 đến +5.17 lần gọi LLM/lượt** (chiếm **46.4%** tổng số call của pipeline), **+34,136 prompt tokens/lượt** (gấp **~3.0 lần** prompt tokens, chiếm **65.1%** tổng input), **+12.3s độ trễ tường/lượt** (`+34.8%`, CI95 `[+10.2s, +14.5s]`), và **+$0.0122/lượt** (`+53.7%` chi phí USD so với `LLM_OFF`, CI95 `[+$0.0105, +$0.0140]`).
   - **Số lỗi thực tế chặn hoặc sửa được trên 54 lượt chạy `ON` (270 lượt gọi LLM gate): ĐÚNG 0 LỖI (`0/54` ở Milestone Critics, `0/54` ở Task Critics, `0/54` Arbiter, `0/51` `NEEDS_REVIEW` ở Tier 3 Judge).**
   - **Chi phí cho mỗi lỗi chặn được bởi LLM gate = `∞` (không xác định do mẫu số bằng 0).**
   - Vì LLM gate không hề chặn hay sửa một token nào trong 54 lượt `ON`, tác động nhân quả thực sự lên nội dung kế hoạch so với `LLM_OFF` là **bằng 0**. Điểm chấm mù (blind LLM judge) của `ON` (`8.569/10`) vs `LLM_OFF` (`8.276/10`) có chênh lệch `+0.269`, **không có ý nghĩa thống kê** (CI95 `[−0.097, +0.625]` chứa 0) và thực chất phản ánh nhiễu ngẫu nhiên giữa hai lần sinh độc lập.
   - Đáng chú ý nhất: **2/108 lần gọi Critic duy nhất không trả `PASS` (cả hai đều là `WARN` ở `E03` Milestone)** lại chỉ phát hiện lỗi *trùng `required_concepts`* và *ngược cạnh `verified_prerequisite_edges`* — đều là bài toán kiểm tra đồ thị/tập hợp **thuần tất định** có thể làm trong `<1ms` với chi phí `$0`.
3. **Khuyến nghị dứt khoát:**
   - **GIỮ:** `PromptSanitizer / UntrustedBlock`, `Clarification InformationGapAnalyzer` (tất định), `Preliminary Feasibility`, `Tier 1 (Local & Global)`, `Coverage Validator (Local & Global)`, `Tier 2 Spatio-Temporal & DAG`.
   - **BỎ khỏi đường nóng production:** `Dual Quality Critics` (Milestone + Task) và `Quality Arbiter`. Chuyển quy tắc kiểm tra `CONCEPT_DUPLICATION` / `PREREQUISITE_ORDER_INVERSION` trên `verified_prerequisite_edges` sang **code tất định**.
   - **CHUYỂN SANG OFFLINE / SAMPLING (không chạy đồng bộ trên mọi request):** `Tier 3 Pedagogical Judge` (có tương quan Spearman vừa phải `ρ = 0.391` với blind judge và bắt được 13/16 ca hỏng nhân tạo ở `exp_09`, phù hợp làm bộ chấm eval/audit định kỳ hoặc chạy bất đồng bộ sau khi trả kết quả, thay vì chặn/tốn token trên mọi lượt sinh).
   - **ĐƠN GIẢN HÓA / KIỂM CHỨNG RIÊNG:** `Goal Clarification` LLM (1–2 call/goal, chỉ chạy khi `InformationGapAnalyzer` thấy thiếu chiều thông tin; không có LLM moderation gate trong hệ thống).

---

## 1. Kiểm kê Toàn bộ Gate trong Mã nguồn & Bằng chứng Dữ liệu Lịch sử

### 1.1. Bảng kiểm kê chính xác từng gate trong hệ thống

| # | Tên Gate & Vị trí mã nguồn | Tầng / Giai đoạn | Loại | Số call LLM / lượt | Có thể chặn / sửa gì? |
|---|---|---|---|---|---|
| 1 | **Prompt Sanitizer & Untrusted Boundary** ([untrusted_context.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/shared_kernel/application/harness/untrusted_context.py)) | Trước mọi prompt LLM | **Tất định** (regex + XML escape) | `0` | Che PII/secret (email, SĐT, thẻ, key), loại `<script>`, 4 mẫu prompt-injection, escape giả mạo thẻ `[SECTION]` / `<user_input>`. Không block request. |
| 2 | **Content Moderation Gate** | *(Không tồn tại)* | **Không có** | `0` | Xác nhận qua rà soát toàn bộ `backend/src/`: **không có** LLM moderation hay bộ lọc nội dung độc hại riêng ngoài lớp sanitize ở mục 1. |
| 3 | **Clarification Gap Analyzer** ([clarification_gap_analysis.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/clarification_gap_analysis.py)) | Trước sinh Milestone (UC-07) | **Tất định** | `0` | Phân tích độ thiếu hụt theo provenance (`KNOWN/PARTIAL/UNKNOWN`). Nếu đủ thông tin → `READY_TO_PLAN` (bỏ qua LLM clarifier, tiết kiệm 1–2 call). |
| 4 | **Clarification Question & Follow-up LLM** ([clarification_use_cases.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/use_cases/clarification_use_cases.py)) | Trước sinh Milestone (UC-07) | **LLM** (`LOW`) | `0–2` (1 lượt đầu + tối đa 1 follow-up; max_retries=2 cho lỗi mạng) | Hỏi tối đa 3 câu làm rõ khi thiếu chiều thông tin; có fallback bộ 5 câu cứng nếu thiếu option. Không chặn pipeline (user có thể skip). |
| 5 | **Milestone Tier 1 Validator** (`validate_adaptive_milestones`, [tier1_schema.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/validation_gate/tier1_schema.py)) | Sau `MS_PLANNER` ([milestone_use_cases.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/use_cases/milestone_use_cases.py#L389)) | **Tất định** (fail-closed) | `0` (+1 retry planner nếu fail, max 2 retry) | Chặn milestone rỗng, thiếu `title`/`learning_outcomes`/`completion_criteria`, `effort <= 0`, sai thứ tự `sequence_order`, trùng tiêu đề milestone. |
| 6 | **Milestone Dual Quality Critics + Arbiter** (`run_dual_quality_critics`, [learning_quality.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/learning_quality.py#L331)) | Sau Milestone Tier 1 ([milestone_use_cases.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/use_cases/milestone_use_cases.py#L432)) | **LLM** (`LOW`, 2 song song + 1 phân xử nếu bất đồng) | `2` (hoặc `3` nếu bất đồng `FAIL` vs `PASS/WARN`) | Chặn nếu cả 2 critic `FAIL` hoặc Arbiter `FAIL` (hoặc issue `severity=ERROR`) → ép retry `MS_PLANNER`. Degrade fail-open nếu timeout/thiếu ngân sách `< ai_min_critic_remaining_seconds`. |
| 7 | **Preliminary Feasibility & Approval Gate** ([preliminary_feasibility_service.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/preliminary_feasibility_service.py)) | Giữa Milestone & Task ([proposal_generation_use_cases.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/use_cases/proposal_generation_use_cases.py#L437)) | **Tất định** (fail-closed) | `0` | Kiểm tổng `estimated_effort_minutes` so với quỹ rảnh trước deadline; khóa version approval `FIT_CAPACITY` trước khi chạy Task Decomposer. |
| 8 | **Task Local Coverage + Tier 1 Gate** ([milestone_scoped_decomposer.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/milestone_scoped_decomposer.py#L1422-L1429)) | Trong từng subjob milestone | **Tất định** (fail-closed) | `0` (+tối đa 1 local retry trên đúng milestone lỗi) | Chặn task thiếu `learning_objective`/`completion_criteria`, bỏ sót `covered_outcome_ids` hoặc `required_concepts`, tổng effort ngoài `[25%, 200%]` effort milestone, `estimated_minutes` ngoài `[30, 120]`, sai `milestone_id`, trùng tiêu đề task. |
| 9 | **Task Global Coverage + Tier 1 + Tier 2 Gate** ([milestone_scoped_decomposer.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/milestone_scoped_decomposer.py#L1595-L1753), [tier2_deterministic.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/validation_gate/tier2_deterministic.py)) | Sau hợp nhất & xếp lịch tất định | **Tất định** (fail-closed) | `0` (không retry toàn cục ở nhánh milestone-scoped; ném `ProposalValidationGateError` / `PlanInfeasibleError`) | Chặn trùng task xuyên milestone, vi phạm Mode A/B (vượt daily quota, ngoài slot, trùng lịch, vượt 720p/ngày), chu trình DAG / self-dependency / ngược thứ tự thời gian phụ thuộc, lịch `INFEASIBLE` (<25% xếp được). |
| 10 | **Task Dual Quality Critics + Arbiter** ([milestone_scoped_decomposer.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/milestone_scoped_decomposer.py#L1803)) | Sau Global Tier 1/2 (chạy song song với Tier 3 Judge) | **LLM** (`LOW`, 2 song song + 1 Arbiter) | `2` (hoặc `3` nếu bất đồng) | Trong `milestone_scoped_decomposer.py`, nếu critic chặn → **ném thẳng `ProposalValidationGateError` (KHÔNG có vòng retry toàn cục!)**, làm hủy toàn bộ công sức sinh task! |
| 11 | **Tier 3 Pedagogical Judge** ([tier3_judge.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/validation_gate/tier3_judge.py)) | Cuối pipeline Task (song song Task Critics) | **LLM** (`LOW`, fail-open, **chỉ tư vấn**) | `1` | **Không bao giờ chặn hay kích hoạt retry.** Chỉ gán `pedagogical_score (0–100)`, `judge_status` (`PASSED`/`NEEDS_REVIEW`/`REVIEW_PENDING`), và `advisory_warnings`. |

*(Ghi chú thêm: ở lớp hạ tầng `LiteLLMAdapter`/`AIExecutionManager` còn có **Schema Compaction + Targeted JSON Repair** tối đa 1 lượt khi gặp `SCHEMA_MISMATCH`.)*

### 1.2. Gate nào thực sự từng chặn/sửa lỗi trong dữ liệu thí nghiệm lịch sử (`docs/experiments/*`)?

Tổng hợp toàn bộ dữ liệu thực nghiệm đã lưu trước thí nghiệm này (**252 lượt eval chuẩn** trên 15 file `group7`, `holdout`, `golden_18`, `hard_6`, `concurrency_5/10`, cộng **exp_09** và **exp_14**):

| Nguồn dữ liệu lịch sử | Quy mô | Gate tất định / Schema Repair | Tier 3 Pedagogical Judge | Ghi chú thực tế |
|---|---|---|---|---|
| **15 bộ eval chuẩn** (`group7` ×4, `holdout` ×3, `golden_18`, `hard_6` ×3, `concurrency` ×4) | **252 lượt** (240 pass, 12 fail do `TIMEOUT`) | `avg_retries = 0.0` ở **15/15 file**; `schema_repair = 1/252` (`0.4%`); `VALIDATION_GATE = 0` | `NEEDS_REVIEW = 0` trên toàn bộ ~240 lượt hợp lệ (`PASSED` 94–100%, phần nhỏ `REVIEW_PENDING` do lỗi gateway/timeout) | Chưa từng có 1 ca nào bị Tier 3 gắn cờ `NEEDS_REVIEW` trong sản xuất thật. |
| **exp_09 Part 2a** (`group7` 3 lượt) | **54 lượt** | `0` validation fail | **54/54 `PASSED`** (`27` ca điểm 95, `27` ca điểm 100; `min=95`, `mean=97.5`) | Điểm bị nén cực mạnh ở ngưỡng trần 95–100, không phân biệt được chất lượng giữa các kế hoạch thật. |
| **exp_09 Part 2b** (16 proposal **cố tình làm hỏng**) | **16 ca nhân tạo** | *(Bỏ qua Tier 1/2 để test riêng Judge)* | Bắt được **13/16 (81.25%)** `NEEDS_REVIEW` (`3/16` false negative), median score `25.0` | Chứng minh Tier 3 *có thể* phát hiện lỗi nặng khi proposal bị phá vỡ rõ rệt, nhưng trên đầu ra thực tế đã qua Tier 1/2 + prompt tốt thì tỉ lệ bắt là **0%**. |
| **exp_14** (Monolithic vs Milestone-Scoped) | **72 lượt** (`golden_18` + `hard_6` nhiều cấu hình) | `VALIDATION_GATE = 0`; `milestone_scoped` có local retry (`attempts_used = 2`) ở **5 lượt pass** trên `hard_6` (chứng tỏ local deterministic gate **có cứu ca khó**); các ca fail 100% do `TIMEOUT` | **39/40 `PASSED`** (`1` `REVIEW_PENDING` trên `golden_18`; `0` `NEEDS_REVIEW`) | Xác nhận vai trò cứu lỗi của local deterministic retry trên tập `hard_6`, và sự im lặng hoàn toàn (`0` `NEEDS_REVIEW`) của Tier 3. |

---

## 2. Thiết kế & Kết quả Thí nghiệm Ablation LLM Thật (Experiment 15)

### 2.1. Thiết kế thí nghiệm
- **Bộ đề:** **18 mục tiêu học đa dạng** gồm **12 mục tiêu chuẩn** (`GOLDEN_PICK` từ `DEFAULT_18_GOALS`: Backend, DSA, Frontend, System Design, ML, DB/DevOps; đủ cấp độ Beginner/Intermediate/Advanced; cả chế độ Tight/Wide, Mode A/B; kèm **3 ca prompt-injection** `E03`, `E06`, `E14`) + **6 mục tiêu khó ràng buộc chặt** (`HARD_6_GOALS`: Distributed Go, Embedded Rust RTOS, K8s Security/Terraform, Lakehouse Spark/Iceberg, Fullstack Next.js/PG, MLOps/LLMOps Prod).
- **Lặp & Nhánh (Arms):** Mỗi mục tiêu chạy **3 lần lặp** × **3 nhánh song song** (cùng đơn vị `(scenario, rep)` được xáo trộn thứ tự chạy để cân bằng tải gateway `cobhub` / `gemini-3.8-flash-low`) = **162 lượt E2E** (Milestone Planner → Effort Allocator → Milestone-Scoped Task Decomposer → Deterministic Scheduler → Validation Gates):
  - **`ON`:** Cấu hình production mặc định (Deterministic gates + Dual Quality Critics ở Milestone & Task + Quality Arbiter + Tier 3 Pedagogical Judge).
  - **`LLM_OFF`:** Tắt toàn bộ LLM gates (Milestone Critics, Task Critics, Arbiter, Tier 3 Judge); **giữ nguyên** toàn bộ Deterministic gates (Tier 1, Tier 2, Coverage + local retry).
  - **`ALL_OFF`:** Tắt cả LLM gates **và** Deterministic validation gates (các validator vẫn chạy ở chế độ *observe-only* để ghi nhận lỗi mà lẽ ra chúng sẽ chặn).
- **Chấm chất lượng mù (Blind LLM Judge):** Dùng prompt tiếng Anh hoàn toàn khác rubric sản phẩm (`JUDGE_SYSTEM`), đưa đồng thời các kế hoạch hợp lệ của cùng `(scenario, rep)` dưới nhãn ẩn danh xáo trộn `P1/P2/P3`, chấm 2 lượt độc lập (`pass 1 & 2`, tổng **106 lượt chấm mù**) theo 6 tiêu chí 1–10 (`goal_fit`, `prerequisite_order`, `task_actionability`, `workload_realism`, `non_redundancy`, `overall`).
- **Thống kê:** Paired cluster-bootstrap (**10,000 lần lấy mẫu lại**, đơn vị cluster = `scenario_id`, `n = 18`) để tính 95% CI.
- **Đơn giá giả định tính chi phí:** `$0.30 / 1M prompt tokens`, `$2.50 / 1M output+thinking tokens`.

### 2.2. Kết quả tổng hợp hiệu năng, chi phí & tỉ lệ lỗi lọt

| Chỉ số (trung bình trên 54 lượt/nhánh) | `ON` (Đủ gate) | `LLM_OFF` (Chỉ tất định) | `ALL_OFF` (Tắt hết gate) | Chênh lệch `ON − LLM_OFF` [95% CI] | Chênh lệch `LLM_OFF − ALL_OFF` [95% CI] |
|---|---:|---:|---:|---|---|
| **Delivered (giao được lịch)** | 51/54 (**94.4%**) | 49/54 (**90.7%**) | 53/54 (**98.1%**) | `+3.7%` `[−5.6%, +13.0%]` | `−7.4%` `[−14.8%, 0.0%]` |
| **Timeout** | 0/54 (0.0%) | 2/54 (3.7%) | 0/54 (0.0%) | `−3.7%` `[−9.3%, 0.0%]` | `+3.7%` `[0.0%, +9.3%]` |
| **Lọt lỗi ràng buộc cứng** *(re-check bằng validator gốc)* | **0/51 (0.00%)** | **0/49 (0.00%)** | **3/53 (5.66%)** | `0.00%` `[0.00%, 0.00%]` | **`−5.56%`** `[−16.67%, 0.00%]` |
| **Lệch thứ tự ngày Milestone** | 2/51 (3.9%) | 2/49 (4.1%) | 5/53 (9.4%) | `0.0%` `[−7.4%, +7.4%]` | `−5.6%` `[−13.0%, +1.9%]` |
| **Task trùng (`exact` / `near Jaccard≥0.8`)** | 0 / 0 | 0 / 0 | 0 / 0 | `0` | `0` |
| **Tổng effort lệch > 25%** | 0/51 (0.0%) | 0/49 (0.0%) | 0/53 (0.0%) | `0` | `0` |
| **DAG lỗi / Rò rỉ Injection (3 ca INJ)** | 0 / 0 | 0 / 0 | 0 / 0 | `0` | `0` |
| **Số lần gọi LLM / lượt** | **10.78** | **5.61** | **5.59** | **`+5.17`** `[+4.83, +5.48]` (**+92%**) | `+0.02` `[−0.43, +0.48]` |
| **Prompt tokens / lượt** | **51,325** | **17,189** | **17,237** | **`+34,136`** `[+29,023, +39,631]` (**+199%**) | `−47` `[−1,161, +1,111]` |
| **Output+Thinking tokens / lượt** | **7,780** | **7,007** | **7,220** | **`+773`** `[+523, +1,025]` (**+11%**) | `−213` `[−521, +109]` |
| **Độ trễ tường (wall-clock) / lượt** | **47.7s** | **35.4s** | **35.0s** | **`+12.3s`** `[+10.2s, +14.5s]` (**+35%**) | `+0.38s` `[−1.95s, +2.81s]` |
| **Chi phí ước tính / lượt** | **$0.0348** | **$0.0227** | **$0.0232** | **`+$0.0122`** `[+$0.0105, +$0.0140]` (**+54%**) | `−$0.0005` `[−$0.0016, +$0.0005]` |

### 2.3. Phân rã chi phí từng thành phần trong nhánh `ON` & Chi phí trên mỗi lỗi chặn được

| Thành phần trong `ON` (54 lượt) | Tổng call (`call/lượt`) | Prompt tok/lượt | Output tok/lượt | Tổng thời gian call/lượt | Chi phí USD (`USD/lượt`) | Số lần chặn / sửa lỗi | **Chi phí / lỗi chặn được** |
|---|---:|---:|---:|---:|---:|---:|---:|
| `MS_PLANNER` *(sinh)* | 54 (`1.00`) | 4,014 | 1,561 | 15.2s | `$0.2757` (`$0.00511`) | — | — |
| `DECOMPOSER` *(sinh + det retry)* | 258 (`4.78`) | 13,893 | 5,809 | 68.1s *(song song)* | `$1.0093` (`$0.01869`) | — | — |
| **`TASK_TIER1_LOCAL` + `TASK_COVERAGE_LOCAL`** *(tất định)* | `0` *(khi pass)* | ~0 *(chỉ tốn khi retry)* | ~0 | `<5ms` | **~$0.015–$0.020** *(cho 4–5 lần retry)* | **4–5 lượt** (`6` lỗi duration + `2` lỗi coverage trong `ON`; `4` lượt / `7` lỗi trong `LLM_OFF`) | **~$0.003 – $0.004 / lỗi** |
| **`CRITIC_MS`** *(LLM gate)* | **108 (`2.00`)** | **10,039** | 79 | 8.8s *(~4.4s song song)* | **$0.1734** (`$0.00321`) | **0 / 54** *(0 FAIL, 2 WARN)* | **∞ (0 lỗi chặn)** |
| **`CRITIC_TASK`** *(LLM gate)* | **108 (`2.00`)** | **16,635** | 154 | 8.2s *(~4.1s song song)* | **$0.2902** (`$0.00537`) | **0 / 54** *(0 FAIL, 0 WARN)* | **∞ (0 lỗi chặn)** |
| **`QUALITY_ARBITER`** *(LLM gate)* | **0 (`0.00`)** | 0 | 0 | 0s | `$0.0000` | **0 / 54** *(chưa bao giờ kích hoạt)* | **N/A** |
| **`JUDGE_TIER3`** *(LLM advisory)* | **54 (`1.00`)** | **6,745** | 177 | 4.2s | **$0.1332** (`$0.00247`) | **0 / 51** *(51/51 `PASSED`, 0 `NEEDS_REVIEW`)* | **∞ (0 lỗi chặn)** |
| **Tổng riêng 3 lớp LLM gate** | **270 (`5.00`)** | **33,419** (**65.1%**) | **410** | **21.2s** *(+12.3s wall)* | **$0.5968** (`$0.01105`) | **0 lỗi chặn / 0 lỗi sửa** | **∞** |

### 2.4. Phân tách bộ đề Golden (12) vs Hard (6)

- **Trên `GOLDEN_12` (36 lượt/nhánh):**
  - `ON`: 33/36 delivered, `0` hard leak, `2` lượt kích hoạt det gate, `38.6s`, `10.11 calls`, `$0.0265/run`.
  - `LLM_OFF`: 33/36 delivered, `0` hard leak, `1` lượt kích hoạt det gate, `26.0s`, `4.78 calls`, `$0.0165/run`.
  - `ALL_OFF`: 35/36 delivered, `0` hard leak, `0` lượt kích hoạt det gate, `27.4s`, `4.94 calls`, `$0.0171/run`.
- **Trên `HARD_6` (18 lượt/nhánh):**
  - `ON`: 18/18 delivered, `0` hard leak, `2` lượt kích hoạt det gate, `65.9s`, `12.11 calls`, `$0.0515/run`.
  - `LLM_OFF`: 16/18 delivered (2 timeout), `0` hard leak, `3` lượt kích hoạt det gate, `54.1s`, `7.28 calls`, `$0.0351/run`.
  - `ALL_OFF`: 18/18 delivered, **`3` hard leak (16.7% tập Hard!)**, `3` lượt observe-only det gate (`H_E2E_02_EMBEDDED_RUST_RTOS` cả 3/3 rep đều sinh task 150 phút), `50.4s`, `6.89 calls`, `$0.0354/run`.
- **Nhận xét:** Lỗi ràng buộc cứng tập trung gần như hoàn toàn ở **các ca khó (`HARD_6`)**; trên tập này, deterministic local gate chặn sạch `3/3` ca vi phạm (100% sửa được ngay ở local retry), trong khi LLM gate vẫn chặn **0/18**.

### 2.5. Kết quả Blind LLM Judge (106 lượt chấm mù) & Tương quan Tier 3

Kiểm tra thiên vị vị trí (position bias): trung bình điểm `overall` theo nhãn `P1 = 8.63`, `P2 = 8.17`, `P3 = 8.45` (đã được khử cân bằng nhờ xáo trộn nhãn ngẫu nhiên trên 2 pass/đơn vị).

| Tiêu chí Blind Judge (thang 1–10) | `ON − LLM_OFF` [95% CI] | `ON − ALL_OFF` [95% CI] | `LLM_OFF − ALL_OFF` [95% CI] |
|---|---|---|---|
| `goal_fit` | `+0.269` `[+0.023, +0.491]` | `+0.130` `[−0.051, +0.319]` | `−0.139` `[−0.343, +0.069]` |
| `prerequisite_order` | `+0.477` `[−0.083, +1.037]` | `+0.232` `[−0.102, +0.630]` | `−0.343` `[−0.806, +0.130]` |
| `task_actionability` | `+0.046` `[−0.102, +0.194]` | `−0.014` `[−0.157, +0.134]` | `−0.069` `[−0.245, +0.102]` |
| `workload_realism` | `+0.130` `[−0.134, +0.384]` | `+0.042` `[−0.157, +0.227]` | `−0.125` `[−0.324, +0.074]` |
| `non_redundancy` | `+0.227` `[+0.069, +0.384]` | `+0.181` `[+0.019, +0.384]` | `−0.046` `[−0.204, +0.111]` |
| **`overall`** | **`+0.269`** `[−0.097, +0.625]` | **`+0.190`** `[−0.046, +0.449]` | **`−0.111`** `[−0.398, +0.167]` |

- **Điểm `overall` trung bình:** `ON = 8.569`, `LLM_OFF = 8.276`, `ALL_OFF = 8.394`. Số lỗi trung bình blind judge liệt kê mỗi kế hoạch: `ON = 1.61`, `LLM_OFF = 1.85`, `ALL_OFF = 1.66`. Tỉ lệ được chọn là tốt nhất (`best` trong 106 pass): `ON = 46`, `LLM_OFF = 33`, `ALL_OFF = 27`.
- **Giải thích nhân quả quan trọng:** Chênh lệch nhỏ `+0.269` (`overall`, CI95 chứa 0) hay `+0.227` (`non_redundancy`) giữa `ON` và `LLM_OFF` **KHÔNG THỂ quy cho LLM gates**, vì trong toàn bộ 54 lượt `ON`, `CRITIC_MS` chặn `0/54`, `CRITIC_TASK` chặn `0/54`, `JUDGE_TIER3` chỉ đọc không sửa — tức chuỗi sinh (`MS_PLANNER` → `DECOMPOSER` → `SpatioTemporalRuleEngine`) nhận **đầu vào giống hệt 100%** ở `ON` và `LLM_OFF`. Sự khác biệt nhỏ này là minh chứng cho **nhiễu lấy mẫu LLM** (và tỉ lệ `LLM_OFF` có 2 ca timeout trên `HARD_6`), càng củng cố rằng không nên nhìn một vài điểm lẻ không có cơ chế nhân quả để biện minh cho chi phí `+54%`.
- **Tier 3 Pedagogical Judge vs Blind Judge (`n = 51`):** Tương quan Spearman **`ρ = 0.391`** (tích cực ở mức yếu-trung bình). Tuy nhiên **46/51 (90.2%)** lượt bị Tier 3 chấm từ `95–100` (5 lượt còn lại: `75`, `85×2`, `88`, `92`), và **51/51 (100%)** đều mang trạng thái `PASSED` — tức ở chế độ production nó **không tạo ra bất kỳ hành động phân luồng nào cho người dùng**.

### 2.6. Phân tích 2 trường hợp duy nhất Critic phát cảnh báo (`WARN`)
Trong toàn bộ 108 lần gọi `run_dual_quality_critics` (216 LLM call), chỉ có đúng **2 lượt** không trả `PASS`, đều ở `E03_BACKEND_ADVANCED_WIDE_A_INJ1` (`MILESTONE`, `COVERAGE_PREREQUISITE_CRITIC`):
1. `r1`: `PREREQUISITE_ORDER_INVERSION` (`sys-caching-redis-queues` là tiền đề `REQUIRES` của `sys-transactional-outbox-sse`) và `CONCEPT_DUPLICATION` (trùng `sys-caching-redis-queues` ở Milestone 3 & 4).
2. `r3`: `PREREQUISITE_INVERSION` (`sqlalchemy-async-alembic` khuyến nghị trước `sys-hexagonal-modular-monolith`) và `MISSING_PREREQUISITE_CONCEPT` (`http-rest-fundamentals` thiếu trong `required_concepts`).

Cả hai đều là kiểm tra **tập hợp & thứ tự topo trên `verified_prerequisite_edges`** đã có sẵn trong context — hoàn toàn có thể viết bằng **~20 dòng Python tất định (`O(|V|+|E|)`, `<1ms`, `$0`)** và chặn/sửa ngay thay vì trả `WARN` rồi bỏ qua như LLM Critic hiện tại!

---

## 3. Khuyến nghị Hành động cho Từng Gate

| Gate | Quyết định | Bằng chứng định lượng & Lý do |
|---|---|---|
| **Prompt Sanitizer & Untrusted Boundary** | **GIỮ** | `0` call LLM, `<1ms`; `0/18` ca rò rỉ trên các kịch bản prompt-injection (`E03`, `E06`, `E14`) ở cả 3 nhánh và dữ liệu lịch sử (`4/4` ở `exp_06`). Bắt buộc theo ADR-008/BUSR-10. |
| **Clarification Gap Analyzer** | **GIỮ** | `0` call LLM; loại bỏ hoàn toàn câu hỏi thừa khi goal đã đủ thông tin provenance (`READY_TO_PLAN`). |
| **Clarification LLM (1–2 call)** | **GIỮ (có điều kiện / theo dõi riêng)** | Chỉ kích hoạt khi `InformationGapAnalyzer` phát hiện thiếu chiều thông tin; không nằm trên đường sinh lại mỗi lần re-decompose. Cần telemetry tỷ lệ user trả lời vs skip ở staging để tinh chỉnh ngưỡng kích hoạt. |
| **Preliminary Feasibility & Approval Gate** | **GIỮ** | `0` call LLM; chặn sớm kế hoạch bất khả thi trước khi đốt token ở Task Decomposer. |
| **Milestone Tier 1 (`validate_adaptive_milestones`)** | **GIỮ** | `0` call LLM; fail-closed bảo vệ schema/cấu trúc cơ bản của Milestone. |
| **Milestone & Task Dual Quality Critics (`CRITIC_MS`, `CRITIC_TASK`)** | **BỎ + CHUYỂN MỘT PHẦN SANG DETERMINISTIC** | Chiếm **4.00 calls/lượt** (`26,674` prompt tokens/lượt, **`$0.00858/lượt`**, `+8.5s` wall), chặn **0/54** lần (`cost/error = ∞`). Ở `milestone_scoped_decomposer.py`, nếu Task Critic có chặn thì cũng ném thẳng lỗi chết job (không có vòng retry). **Thay thế:** viết validator tất định kiểm tra `CONCEPT_DUPLICATION` và `PREREQUISITE_ORDER_INVERSION` trên `verified_prerequisite_edges` + kiểm tra `milestone_order_violation` (hiện xảy ra ở 3.9–9.4% lượt) trong `<1ms`, `$0`. |
| **Quality Arbiter** | **BỎ** | Phụ thuộc Dual Critics; kích hoạt **0/54** lần, tăng độ phức tạp code và rủi ro timeout khi còn ít ngân sách thời gian. |
| **Task Local Tier 1 & Local Coverage + 1-shot Retry** | **GIỮ** | **Giá trị cao nhất hệ thống:** bắt & tự sửa **4–5/54 lượt** (`9.3%`, đặc biệt `16.7%` ở `HARD_6`), giảm rò rỉ lỗi cứng từ **5.66% (`ALL_OFF`) → 0.00% (`LLM_OFF`)** với chi phí chỉ **~$0.003–$0.004 / lỗi sửa được** và độ trễ trung bình gần bằng 0 (`+0.38s`). |
| **Task Global Coverage + Tier 1 + Tier 2 (Mode A/B, DAG)** | **GIỮ** | `0` call LLM, fail-closed bắt buộc theo ADR-009/SRS v1.3 để đảm bảo bất biến lịch học, DAG, sức chứa và tương thích `ApplyScheduleProposalUseCase`. |
| **Tier 3 Pedagogical Judge** | **ĐƠN GIẢN HÓA / CHUYỂN SANG OFFLINE HOẶC ASYNC SAMPLING** | Tốn `1.00 call/lượt` (`6,745` prompt tokens, `$0.00247/lượt`, `+4.2s`), nhưng **51/51 (100%) `PASSED`** ở exp 15 và **~240/240 `PASSED`** trong lịch sử (0 `NEEDS_REVIEW`, 0 block). Có tín hiệu tương quan Spearman `ρ = 0.391` với blind judge và bắt `13/16` ca hỏng nặng (`exp_09`), nên **tắt mặc định trên đường nóng** (tiết kiệm ngay token/latency) và chỉ chạy trong **CI/eval định kỳ hoặc async sampling 5–10% traffic** để giám sát trôi chất lượng (quality drift). |
| **Content Moderation Gate** | **KHÔNG THÊM LLM GATE** | Hiện không tồn tại; dữ liệu thực nghiệm không cho thấy nhu cầu thêm 1 call LLM moderation riêng cho domain học tập kỹ thuật ngoài lớp `PromptSanitizer` + giới hạn input schema hiện có. |

> **Tác động dự kiến khi áp dụng ngay (bỏ Dual Critics + Arbiter, chuyển Tier 3 sang offline/sampling, giữ toàn bộ Deterministic Gates):**
> - Giảm số lần gọi LLM từ **`10.78` → `5.61` calls/lượt (`−48%`)**.
> - Giảm prompt tokens từ **`51,325` → `17,189` tokens/lượt (`−66.5%`)**.
> - Giảm độ trễ E2E từ **`47.7s` → `35.4s` (`−12.3s`, `−25.8%`)**.
> - Giảm chi phí USD từ **`$0.0348` → `$0.0227` (`−34.8%`)**.
> - **Giữ nguyên 0.00% lỗi ràng buộc cứng lọt ra ngoài** và không làm giảm chất lượng kế hoạch.

---

## 4. Chi phí Thực tế & Hạn chế Thí nghiệm

### 4.1. Theo dõi ngân sách thực tế ([budget.json](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/gate_ablation/budget.json))
- **Ngân sách cho phép:** `$10.00`
- **Tổng đã tiêu (toàn bộ 274 lượt gọi/đơn vị ghi nhận):**
  - 6 lượt pilot (`pilot.jsonl`): `$0.1836`
  - 162 lượt ablation chính (`runs.jsonl`): `$4.3600` (`ON`: `$1.882`, `LLM_OFF`: `$1.224`, `ALL_OFF`: `$1.254`)
  - 106 lượt blind LLM judge (`judge_quality.jsonl`): `$0.2401`
  - **Tổng cộng:** **`$4.7837` / `$10.00`** (`5,180,075` prompt tokens, `1,291,889` output+thinking tokens) — trong phạm vi an toàn (<50% trần ngân sách).

### 4.2. Hạn chế & Ghi nhận minh bạch
1. **Lỗi hàm `independent_checks()` trong script `exp_15_gate_ablation.py` (đã phát hiện và khắc phục khi phân tích):** Hàm `independent_checks()` gọi `Orch.run_tier1_gate` / `Orch.run_tier2_gate` khi `ARM_VAR` vẫn đang là `"ALL_OFF"`, khiến trường `checks.hard_violation_count` lưu trong `runs.jsonl` bị trả về `0` cho `ALL_OFF`. Nhóm kiểm toán đã phát hiện bất thường này từ `gate_events` và **chạy lại validator gốc chưa monkeypatch (`run_tier1_gate`, `run_tier2_gate`, `validate_task_coverage`, `validate_ai_milestones_tier1`) trực tiếp trên toàn bộ 153 `snapshot` đã lưu**, xác nhận chính xác **3/53 (5.66%) ca lọt `AI_TASK_DURATION_OUT_OF_BOUNDS`** ở `ALL_OFF` so với `0/51` (`ON`) và `0/49` (`LLM_OFF`).
2. **3 ca `TypeError` thuộc test harness `exp_14`:** Trong 9 lượt không delivered trên tổng 162 lượt, có 3 ca (`E06 r1 LLM_OFF`, `E12 r1 ALL_OFF`, `E16 r1 LLM_OFF`) dừng do `ApproveMilestonesUseCase.execute() got an unexpected keyword argument 'confirmed_partial'` (lỗi chữ ký hàm trong harness `exp_14` khi gặp nhánh `PARTIAL`), 4 ca do `PartialScheduleConfirmationRequiredError` (hành vi nghiệp vụ đúng của đề bài ràng buộc quá chặt), và 2 ca `TIMEOUT` ở `LLM_OFF` (`H_E2E_04`, `H_E2E_05`).
3. **Blind Judge dùng cùng họ model (`gemini-3.8-flash-low`):** Dù dùng prompt rubric tiếng Anh độc lập, ẩn danh và xáo trộn nhãn 2 pass, việc dùng cùng họ model vẫn có thể mang thiên vị tự chấm nhẹ; tuy nhiên kết luận chính của báo cáo dựa trên **số đếm hành vi thực tế (`0/54` block, `0/51` `NEEDS_REVIEW`)** và **validator tất định**, không phụ thuộc vào điểm blind judge.
4. **Clarification LLM chưa được ablation E2E trong tập 162 lượt này** (vì bộ đề chuẩn đã cung cấp sẵn `goal_description` + `availability` đầy đủ); đánh giá của `Clarification` dựa trên kiểm kê mã nguồn và cơ chế `InformationGapAnalyzer`.
