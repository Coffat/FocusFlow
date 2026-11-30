# Báo cáo Kiểm toán Personalization Harness — FocusFlow

- **Ngày kiểm toán**: 2026-11-27
- **Phạm vi**: Đánh giá 3 tầng (Tầng 1: Trace kỹ thuật tĩnh/offline; Tầng 2: Ablation thực nghiệm trên LLM thật; Tầng 3: Thiết kế đo hiệu quả học tập trên người dùng thật) cho hệ thống cá nhân hóa (`learner_profiles`, `learner_memory_items`, `learner_concept_masteries`) của FocusFlow.
- **Tác giả / Công cụ**: Personalization Harness Auditor (không chỉnh sửa code sản phẩm, không sửa `.env`, không in secret).

---

## 0. Kết luận điều hành (Executive Summary)

> **Kết luận thẳng: MỘT PHẦN — CƠ CHẾ PROFILE HOẠT ĐỘNG THẬT, NHƯNG LAYER MEMORY & MASTERY HIỆN TẠI ĐANG GẦN NHƯ VÔ TÁC DỤNG (THẬM CHÍ GÂY NHIỄU NHẸ).**

| Thành phần cá nhân hóa | Trạng thái hiện tại (Shipped) | Bằng chứng chính |
|---|---|---|
| **`learner_profiles` (`opt_session_minutes`, `estimation_bias_beta`)** | **CÓ hoạt động** | Ghi thật từ `StudySessionCompletedEvent` → Taskiq `aggregate_learner_srl_profile` → đưa vào prompt & deterministic scheduler. Ablation: `E_PROFILE_ONLY − A_OFF` tăng `time_fit` **+0.792** (95% CI `[0.458, 1.125]`, 7/8 persona) và giảm sai lệch thời lượng trung bình từ **12.54 phút** xuống **2.06 phút**. |
| **`learner_profiles.peak_productivity_slots`** | **KHÔNG (Dead parameter)** | Tính toán ở `AggregateSrlProfileUseCase`, nhưng bị bỏ qua hoàn toàn trong `SpatioTemporalRuleEngine` (`_ = (peak_productivity_slots, ...)`). |
| **`learner_concept_masteries` trong LLM prompt** | **KHÔNG (100% bị rớt âm thầm)** | Bug lệch tên thuộc tính `concept_id` (DTO) vs `concept_key` (`RoadmapContextBuilder`) làm `"concept_masteries": []` ở mọi prompt production. |
| **`learner_memory_items` trong LLM prompt** | **KHÔNG hiệu quả (nhiễu nhẹ)** | Chỉ có 2 writer (`PROVE_MODE` ghi UUID mù, `WEEKLY_REVIEW` bị rớt `bottleneck` khi đọc); không có writer `PREFERENCE` / `INFERRED`. Ablation: `B_SHIPPED − E_PROFILE_ONLY` cho `overall = −0.062` (`CI [-0.208, 0.083]`) và **`weakness_targeting = −0.208` (`CI [-0.375, -0.063]`, 0/8 persona cải thiện)**. |
| **Tiềm năng nếu vá đúng pipeline (`D_UPPER`)** | **CÓ tác động rõ rệt** | Khi memory chứa sở thích/điểm yếu đọc được và mastery dùng tên khái niệm dễ đọc, `D_UPPER − B_SHIPPED` tăng `overall` **+0.500** (`CI [0.208, 0.771]`, 6/8 persona), `preference_fit` **+0.792** (`CI [0.354, 1.229]`), `weakness_targeting` **+0.313** (`CI [0.125, 0.521]`). |
| **Hiệu quả học tập trên người dùng thật (Tầng 3)** | **CHƯA CÓ DỮ LIỆU** | Repo chưa có dữ liệu telemetry/cohort từ người dùng thật; không suy diễn hay bịa số liệu. |

**Tổng chi phí API thực tế của đợt kiểm toán**: **~$2.65 USD** (smoke 20 runs ≈ `$0.21` + ablation chính 240 runs ≈ `$2.44`, trong trần ngân sách `$10.00`).

---

## 1. Tầng 1 — Trace kỹ thuật tĩnh / Offline ($0)

### 1.1. Bản đồ Ghi (Write Path): Dữ liệu có được ghi từ sự kiện thật không?

| Bảng | Nguồn ghi thật trong Production | Sự kiện KHÔNG ghi / Dead code |
|---|---|---|
| `learner_profiles` | **CÓ**: Khi kết thúc phiên học (`FinalizeStudySessionUseCase`, [session_use_cases.py:615](file:///Users/vuthang/Documents/FocusFlow/backend/src/execution/application/use_cases/session_use_cases.py#L615)), `StudySession.finalize()` phát `StudySessionCompletedEvent` ([study_session.py:443-452](file:///Users/vuthang/Documents/FocusFlow/backend/src/execution/domain/models/study_session.py#L443-L452)) → ghi `outbox_events` → Outbox relay đăng ký tại [account/presentation/tasks.py:521-525](file:///Users/vuthang/Documents/FocusFlow/backend/src/account/presentation/tasks.py#L521-L525) gọi Taskiq worker `aggregate_learner_srl_profile` ([tasks.py:36-86](file:///Users/vuthang/Documents/FocusFlow/backend/src/account/presentation/tasks.py#L36-L86)) → `AggregateSrlProfileUseCase.execute()` ([aggregate_srl_profile_use_case.py:73-128](file:///Users/vuthang/Documents/FocusFlow/backend/src/account/application/use_cases/profile/aggregate_srl_profile_use_case.py#L73-L128)). Cần `COLD_START_MIN_SESSIONS = 3` phiên hoàn thành (dòng 15, 85). | **Heartbeat** ([session_use_cases.py:384-436](file:///Users/vuthang/Documents/FocusFlow/backend/src/execution/application/use_cases/session_use_cases.py#L384-L436)) chỉ cập nhật `last_heartbeat_at`, `actual_minutes` và `SCRATCHPAD`; **không** ghi learner model. Lưu ý lệch default cold-start: `25` phút trong `AggregateSrlProfileUseCase` (dòng 91) vs `45` phút trong `LearnerProfileQueryAdapter` ([learner_profile_query_adapter.py:41](file:///Users/vuthang/Documents/FocusFlow/backend/src/account/infrastructure/adapters/learner_profile_query_adapter.py#L41)). |
| `learner_memory_items` | **CHỈ CÓ 2 WRITER THẬT** qua `LearnerMemoryQueryPort.upsert_memory_and_mastery_feedback` ([learner_profile_query_adapter.py:135-239](file:///Users/vuthang/Documents/FocusFlow/backend/src/account/infrastructure/adapters/learner_profile_query_adapter.py#L135-L239)):<br>1) **Prove Mode**: `SubmitMilestoneProofUseCase` ([intelligence.py:544-578](file:///Users/vuthang/Documents/FocusFlow/backend/src/evaluation/application/use_cases/intelligence.py#L544-L578)) ghi `category="KNOWLEDGE"`, `epistemic_level="OBSERVED"`, `status="PENDING"`, `memory_key="prove_mode:milestone:<uuid>"`.<br>2) **Weekly Review**: `GenerateWeeklyReviewUseCase` ([intelligence.py:927-954](file:///Users/vuthang/Documents/FocusFlow/backend/src/evaluation/application/use_cases/intelligence.py#L927-L954)) ghi `category="BEHAVIOR"`, `epistemic_level="OBSERVED"`, `status="PENDING"`, `memory_key="weekly_review:<roadmap_id>:<period_end>"`. | - **Task completion** và **Takeaway / Check-in Reflection trong phiên học** ([session_use_cases.py:586-601](file:///Users/vuthang/Documents/FocusFlow/backend/src/execution/application/use_cases/session_use_cases.py#L586-L601), [study_session.py:436-439](file:///Users/vuthang/Documents/FocusFlow/backend/src/execution/domain/models/study_session.py#L436-L439)) **không** ghi vào `learner_memory_items`.<br>- **Không có writer nào** ghi `PREFERENCE`, `INTERACTION`, hoặc `INFERRED`. Luật `INFERRED` (`sample_size >= 3`, `confidence >= 0.7`, `>= 7 evidence records`) tại [learner_memory.py:62-70](file:///Users/vuthang/Documents/FocusFlow/backend/src/account/domain/models/learner_memory.py#L62-L70) và [ai-harness-runtime.md:28](file:///Users/vuthang/Documents/FocusFlow/docs/engineering/ai-harness-runtime.md#L28) là **dead code ở runtime** (chỉ chạy trong unit test).<br>- Router [account/presentation/routers.py:195-230](file:///Users/vuthang/Documents/FocusFlow/backend/src/account/presentation/routers.py#L195-L230) chỉ có `GET /learner-memory`, `PATCH /learner-memory/{memory_id}`, `POST /learner-memory/reset`; **không có endpoint `POST`** để người học tự tạo explicit preference. |
| `learner_concept_masteries` | **CHỈ CÓ 1 WRITER THẬT**: `SubmitMilestoneProofUseCase` ([intelligence.py:571-577](file:///Users/vuthang/Documents/FocusFlow/backend/src/evaluation/application/use_cases/intelligence.py#L571-L577)) ghi `concept_key="milestone:<uuid>"`, `last_evidence_type="PROVE_MODE"`. Điểm được blend theo công thức `0.4 * old + 0.6 * new` ([learner_profile_query_adapter.py:233-234](file:///Users/vuthang/Documents/FocusFlow/backend/src/account/infrastructure/adapters/learner_profile_query_adapter.py#L233-L234)). | - Task completion đơn thuần không ghi mastery (đúng invariant [ai-harness-runtime.md:29](file:///Users/vuthang/Documents/FocusFlow/docs/engineering/ai-harness-runtime.md#L29)).<br>- `EVIDENCED_TAKEAWAY` được khai báo trong domain check ([learner_memory.py:106](file:///Users/vuthang/Documents/FocusFlow/backend/src/account/domain/models/learner_memory.py#L106)) và adapter allowlist ([learner_profile_query_adapter.py:210](file:///Users/vuthang/Documents/FocusFlow/backend/src/account/infrastructure/adapters/learner_profile_query_adapter.py#L210)), nhưng **không có bất kỳ writer nào sinh ra giá trị này** (dead path). |

### 1.2. Bản đồ Đọc & Đưa vào Prompt (Read & Injection Path): 7 đứt gãy đã xác minh

Hệ thống **có** wire `LearnerMemoryQueryPort` vào DI thật tại [planning/presentation/deps.py:310-313,440,485,636](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/presentation/deps.py#L310-L313), [planning/presentation/tasks.py:92,116,160](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/presentation/tasks.py#L92), [evaluation/presentation/deps.py:110-113,275,324,350,369](file:///Users/vuthang/Documents/FocusFlow/backend/src/evaluation/presentation/deps.py#L110-L113), với flag `learner_memory_enabled = True` ([config.py:221](file:///Users/vuthang/Documents/FocusFlow/backend/src/shared_kernel/config.py#L221)), và `load_planning_harness_context_inputs()` ([harness_support.py:39-66](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/harness_support.py#L39-L66)) thực sự truy vấn DB. Tuy nhiên, dữ liệu bị đứt gãy nghiêm trọng trước khi tới được quyết định của LLM/Scheduler:

1. **BUG #1 (Nghiêm trọng — Rớt 100% `concept_masteries` trước khi vào prompt)**:
   - `LearnerProfileQueryAdapter.list_concept_masteries()` ([learner_profile_query_adapter.py:124-131](file:///Users/vuthang/Documents/FocusFlow/backend/src/account/infrastructure/adapters/learner_profile_query_adapter.py#L124-L131)) trả về `ConceptMasterySnapshotDTO` với thuộc tính **`concept_id`** ([account/public_api.py:264-271](file:///Users/vuthang/Documents/FocusFlow/backend/src/account/public_api.py#L264-L271)).
   - Nhưng `RoadmapContextBuilder.format_learner_memory_layer()` ([roadmap_context_builder.py:710-727](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/roadmap_context_builder.py#L710-L727)) lại đọc `getattr(mastery, "concept_key", "")` (dòng 717) và `getattr(mastery, "last_evidence_type", "")` (dòng 719). Vì `ConceptMasterySnapshotDTO` không có thuộc tính `concept_key`, `ckey` luôn là `""` → nhánh `if ckey:` (dòng 720) **luôn False**.
   - Kết quả: `"concept_masteries": []` ở mọi stage gọi `assemble_harness_context()` — Goal Clarification ([clarification_use_cases.py:1025-1034](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/use_cases/clarification_use_cases.py#L1025-L1034)), Milestone Planning ([milestone_use_cases.py:276-289](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/use_cases/milestone_use_cases.py#L276-L289)), Task Decomposition monolithic ([proposal_generation_use_cases.py:550-566](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/use_cases/proposal_generation_use_cases.py#L550-L566)), và Milestone-Scoped Decomposer ([milestone_scoped_decomposer.py:1174-1192](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/milestone_scoped_decomposer.py#L1174-L1192)).

2. **BUG #2 (Weekly Review bị mất `bottleneck` khi đọc)**:
   - `GenerateWeeklyReviewUseCase` ([intelligence.py:938-944](file:///Users/vuthang/Documents/FocusFlow/backend/src/evaluation/application/use_cases/intelligence.py#L938-L944)) lưu `value = {"summary": strengths_feedback, "bottleneck": bottlenecks_feedback, ...}`.
   - Khi đọc ra ở `LearnerProfileQueryAdapter.list_active_memory_items()` ([learner_profile_query_adapter.py:84-87](file:///Users/vuthang/Documents/FocusFlow/backend/src/account/infrastructure/adapters/learner_profile_query_adapter.py#L84-L87)), adapter chỉ lấy `val.get("summary")` → **toàn bộ `bottleneck` và `quantitative_summary` bị bỏ rơi**, chỉ còn lại lời khen điểm mạnh.

3. **BUG #3 (UUID mù trong Prove Mode memory & mastery)**:
   - Prove Mode ghi `prove_mode:milestone:<uuid>` và `concept_key="milestone:<uuid>"` ([intelligence.py:551-576](file:///Users/vuthang/Documents/FocusFlow/backend/src/evaluation/application/use_cases/intelligence.py#L551-L576)). Chỉ API UI `ListConceptMasteriesUseCase` ([account/application/use_cases/learner_memory.py:73-86](file:///Users/vuthang/Documents/FocusFlow/backend/src/account/application/use_cases/learner_memory.py#L73-L86)) giải mã `milestone:<uuid>` sang `title`; đường đưa vào LLM prompt giữ nguyên UUID mù nên LLM không biết người học yếu khái niệm nào.

4. **BUG #4 (Goal Clarification `observed_dimensions` gần như chết ở production)**:
   - [clarification_use_cases.py:927-936](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/use_cases/clarification_use_cases.py#L927-L936) chỉ nhận memory có `status == "CONFIRMED"` và khớp substring `"preference"`, `"learning_style"`, `"experience"`, `"project"`, `"depth"`. Cả 2 writer thật đều ghi `status="PENDING"` với key `prove_mode:...` và `weekly_review:...` → vòng lặp memory không bao giờ kích hoạt (chỉ nhánh `masteries` dòng 937-938 kích hoạt `PRIOR_KNOWLEDGE, PRACTICAL_EXPERIENCE` khi đã có ≥1 bài Prove Mode).

5. **BUG #5 (`peak_productivity_slots` là dead parameter trong Deterministic Scheduler)**:
   - Dù `AggregateSrlProfileUseCase` tính `peak_productivity_slots` ([aggregate_srl_profile_use_case.py:108-111](file:///Users/vuthang/Documents/FocusFlow/backend/src/account/application/use_cases/profile/aggregate_srl_profile_use_case.py#L108-L111)) và được truyền qua [proposal_generation_use_cases.py:761](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/use_cases/proposal_generation_use_cases.py#L761) / [milestone_scoped_decomposer.py:1629](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/milestone_scoped_decomposer.py#L1629), cả hai hàm xếp lịch của `SpatioTemporalRuleEngine` đều bỏ qua trắng trợn: `_ = (peak_productivity_slots, ...)` tại [spatio_temporal_engine.py:3097](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/domain/services/spatio_temporal_engine.py#L3097) và [spatio_temporal_engine.py:3972-3977](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/domain/services/spatio_temporal_engine.py#L3972-L3977).

6. **BUG #6 (System prompt không hề hướng dẫn LLM dùng memory/mastery)**:
   - Toàn bộ file [roadmap_skills.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/roadmap_skills.py) có **0** dòng nhắc tới `[USER_CONTEXT]`, `active_memories`, `concept_masteries`, hay quy tắc ưu tiên điểm yếu/sở thích từ memory.

7. **Điểm hoạt động đúng thiết kế**:
   - `opt_session_minutes` đi thông suốt vào prompt ([roadmap_context_builder.py:305,358,575](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/roadmap_context_builder.py#L575), [proposal_generation_use_cases.py:547,555](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/use_cases/proposal_generation_use_cases.py#L547)) và `compute_schedule_budget()` ([roadmap_context_builder.py:454-463](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/roadmap_context_builder.py#L454-L463)).
   - `estimation_bias_beta` được giấu khỏi LLM (đúng thiết kế D2 tại [roadmap_context_builder.py:573](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/roadmap_context_builder.py#L573)) và thực sự nhân vào `effective_efforts` trong deterministic scheduler ([spatio_temporal_engine.py:3099-3113](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/domain/services/spatio_temporal_engine.py#L3099-L3113)).
   - `ContextEngine` ([context_engine.py:55,93-103](file:///Users/vuthang/Documents/FocusFlow/backend/src/shared_kernel/application/harness/context_engine.py#L55)) thực thi chặt invariant cấm raw history (`study_sessions`, `study_notes`, `schedule_change_logs`).

---

## 2. Tầng 2 — Ablation thực nghiệm với LLM thật

### 2.1. Thiết kế thực nghiệm

- **Script**: [exp_15_personalization_ablation.py](file:///Users/vuthang/Documents/FocusFlow/scripts/experiments/exp_15_personalization_ablation.py), phân tích bằng [exp_15_analyze.py](file:///Users/vuthang/Documents/FocusFlow/scripts/experiments/exp_15_analyze.py).
- **Dữ liệu gốc**: [exp_15_personalization_ablation_raw.jsonl](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/exp_15_personalization_ablation_raw.jsonl) (**240 quan sát**, 0 lỗi), tóm tắt JSON tại [exp_15_personalization_ablation_summary.json](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/exp_15_personalization_ablation_summary.json).
- **Ma trận thử nghiệm**: **8 persona** đa dạng lĩnh vực & khung thời gian (`P1_python_evening` 30p, `P2_sql_weekend` 90p, `P3_ielts_morning` 45p, `P4_calculus_theory` 60p, `P5_guitar_short` 25p, `P6_ml_project` 75p, `P7_stats_review` 50p, `P8_ux_mixed` 40p) × **5 điều kiện** × **3 lần lặp (reps)** × **2 lượt (Turn 1 → mô phỏng Prove Mode yếu 0.25–0.45 → Turn 2)** = **240 runs**.
- **5 điều kiện**:
  1. `A_OFF`: Profile cold-start (`opt_session_minutes=45`), không memory/mastery.
  2. `E_PROFILE_ONLY`: Chỉ bật learned `opt_session_minutes` của persona, không memory/mastery (tách riêng hiệu ứng profile).
  3. `B_SHIPPED`: Giống hệt code đang ship (profile + Prove Mode UUID mù + Weekly Review chỉ còn `summary`; `concept_masteries` bị rớt thành `[]` qua đúng `RoadmapContextBuilder.assemble_harness_context`).
  4. `C_FIXED`: Như `B_SHIPPED` nhưng vá BUG #1 (`concept_masteries` không còn bị rớt, nhưng vẫn giữ `milestone:<uuid>` mù như writer hiện tại).
  5. `D_UPPER`: Trần trên nếu sửa cả writer/extraction — profile + memory `PREFERENCE`/`BEHAVIOR`/`KNOWLEDGE` đọc được + mastery key dạng `concept:<tên khái niệm>`.
- **Model thật**: Sinh kế hoạch dùng `LLM_MODEL_MEDIUM` (`gemini-3.8-flash-medium`, `thinking="LOW"`), dùng **đúng system prompt sản phẩm** (`TASK_DECOMPOSER_SKILL`) và **đúng `RoadmapContextBuilder.assemble_harness_context`**. Chấm điểm độc lập bằng **Blind LLM Judge** dùng model và prompt khác (`LLM_MODEL_LOW = gemini-3.8-flash-low`, thang nguyên 1–5 trên `preference_fit`, `weakness_targeting`, `time_fit`, `overall`, không biết điều kiện nào sinh ra kế hoạch).
- **Thống kê**: Cluster-bootstrap theo persona (5,000 mẫu lặp, cluster = 8 persona để tránh thổi phồng bậc tự do từ reps/turns).

### 2.2. Kết quả trung bình theo điều kiện (Mean & 95% Cluster-Bootstrap CI, N = 48 obs/điều kiện)

| Điều kiện | `j:overall` (1–5) | `j:preference_fit` (1–5) | `j:weakness_targeting` (1–5) | `j:time_fit` (1–5) | `d:pref_type_share` | `d:weak_task_share` | `d:mean_abs_dev_opt` (phút) | `d:frac_within15_opt` | `d:outcome_coverage` | `d:minutes_in_range` |
|---|---|---|---|---|---|---|---|---|---|---|
| **`A_OFF`** | 3.354 `[3.042, 3.667]` | 3.271 `[2.729, 3.854]` | 3.708 `[3.354, 4.083]` | 3.812 `[3.146, 4.438]` | 0.383 | 0.582 | 12.535 `[7.07, 18.94]` | 0.851 | 1.000 | 1.000 |
| **`E_PROFILE_ONLY`** | 3.438 `[3.083, 3.812]` | 3.188 `[2.667, 3.792]` | 3.750 `[3.375, 4.146]` | 4.604 `[4.146, 4.938]` | 0.414 | 0.568 | 2.056 `[0.31, 4.50]` | 0.963 | 1.000 | 0.979 |
| **`B_SHIPPED`** | 3.375 `[3.021, 3.729]` | 3.188 `[2.625, 3.833]` | 3.542 `[3.250, 3.875]` | 4.521 `[4.042, 4.854]` | 0.391 | 0.567 | 2.264 `[0.50, 4.56]` | 0.973 | 1.000 | 1.000 |
| **`C_FIXED`** | 3.396 `[3.083, 3.688]` | 3.250 `[2.750, 3.771]` | 3.604 `[3.271, 3.979]` | 4.729 `[4.375, 4.958]` | 0.387 | 0.584 | 1.743 `[0.44, 3.49]` | 0.968 | 1.000 | 1.000 |
| **`D_UPPER`** | **3.875** `[3.542, 4.188]` | **3.979** `[3.562, 4.375]` | **3.854** `[3.438, 4.250]` | **4.792** `[4.500, 4.979]` | **0.443** | **0.584** | **1.278** `[0.25, 2.68]` | **0.988** | 1.000 | 1.000 |

### 2.3. So sánh ghép cặp (Paired Cluster-Bootstrap theo 8 persona, gộp cả 2 lượt)

Dấu `*` chỉ khoảng tin cậy 95% không chứa 0 (có ý nghĩa thống kê):

| Cặp so sánh | Ý nghĩa kiểm định | `j:overall` | `j:preference_fit` | `j:weakness_targeting` | `j:time_fit` | `d:pref_type_share` |
|---|---|---|---|---|---|---|
| **`E_PROFILE_ONLY − A_OFF`** | Hiệu ứng riêng của `opt_session_minutes` | `+0.083` `[-0.042, 0.229]` (3/8) | `−0.083` `[-0.292, 0.083]` (2/8) | `+0.042` `[-0.104, 0.208]` (2/8) | **`+0.792*`** `[0.458, 1.125]` (7/8) | `+0.031` `[-0.021, 0.102]` (5/8) |
| **`B_SHIPPED − E_PROFILE_ONLY`** | Giá trị gia tăng của Memory/Mastery **đang ship** | `−0.062` `[-0.208, 0.083]` (3/8) | `+0.000` `[-0.208, 0.229]` (2/8) | **`−0.208*`** `[-0.375, -0.063]` (0/8) | `−0.083` `[-0.333, 0.104]` (1/8) | `−0.023` `[-0.063, 0.025]` (2/8) |
| **`C_FIXED − B_SHIPPED`** | Chỉ vá lỗi rớt `concept_key` (vẫn giữ UUID mù) | `+0.021` `[-0.208, 0.250]` (4/8) | `+0.063` `[-0.167, 0.271]` (5/8) | `+0.062` `[-0.021, 0.167]` (3/8) | `+0.208` `[-0.042, 0.500]` (2/8) | `−0.003` `[-0.058, 0.047]` (5/8) |
| **`D_UPPER − E_PROFILE_ONLY`** | Giá trị gia tăng của Memory/Mastery **làm đúng** | **`+0.438*`** `[0.229, 0.688]` (7/8) | **`+0.792*`** `[0.417, 1.167]` (7/8) | **`+0.104*`** `[0.021, 0.188]` (4/8) | `+0.188` `[-0.042, 0.542]` (2/8) | `+0.030` `[-0.031, 0.073]` (7/8) |
| **`D_UPPER − B_SHIPPED`** | Khoảng cách giữa trần tiềm năng và code hiện tại | **`+0.500*`** `[0.208, 0.771]` (6/8) | **`+0.792*`** `[0.354, 1.229]` (7/8) | **`+0.313*`** `[0.125, 0.521]` (5/8) | `+0.271` `[0.000, 0.625]` (2/8) | `+0.052` `[-0.006, 0.108]` (6/8) |
| **`D_UPPER − A_OFF`** | Toàn bộ hiệu ứng cá nhân hóa (Profile + Memory đúng) | **`+0.521*`** `[0.250, 0.771]` (7/8) | **`+0.708*`** `[0.312, 1.104]` (6/8) | `+0.146` `[-0.042, 0.354]` (4/8) | **`+0.979*`** `[0.500, 1.521]` (7/8) | `+0.060` `[-0.004, 0.134]` (7/8) |

**Phân tích theo lượt (Turn 1 vs Turn 2)**:
- Ở Turn 2 (sau khi mô phỏng người học làm Prove Mode Turn 1 bị điểm yếu 0.25–0.45), khoảng cách `D_UPPER − B_SHIPPED` trên `j:overall` mở rộng từ **+0.458** (Turn 1, `CI [0.167, 0.750]`) lên **+0.542** (Turn 2, `CI [0.125, 0.958]`). Trong khi đó, `B_SHIPPED − E_PROFILE_ONLY` vẫn âm ở cả 2 lượt (`−0.083` ở Turn 1 và `−0.042` ở Turn 2).
- **Tuân thủ ràng buộc**: `outcome_coverage = 1.000` (100% ở cả 240 runs), `minutes_in_range = 1.000` (239/240 runs, chỉ 1 ca ở `E_PROFILE_ONLY` vượt nhẹ). Đáng chú ý, tỷ lệ `schema_valid` thô (validate trực tiếp `TaskProposalLLMOutput` không qua retry/normalizer) chỉ đạt 33%–48% đồng đều ở mọi điều kiện, nguyên nhân 100% là LLM sinh trường `dependencies` theo tên `from_task_id/to_task_id` hoặc `depends_on` thay vì `predecessor_id/successor_id` — đây là lỗi schema prompt chung, không phụ thuộc memory.

### 2.4. Chi phí thực tế

Đơn giá quy đổi thận trọng (`$0.30 / 1M input tokens`, `$2.50 / 1M output + thinking tokens`, do gateway proxy không trả billing trực tiếp):

| Tệp chạy | Số runs (lỗi) | Gen Prompt Tokens | Gen Output Tokens | Gen Thinking Tokens | Chi phí Gen (ước tính) | Chi phí Judge (ước tính*) | Tổng (USD) |
|---|---|---|---|---|---|---|---|
| [exp_15_smoke_raw.jsonl](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/exp_15_smoke_raw.jsonl) | 20 (0) | 25,183 | 25,841 | 48,019 | `$0.1922` | `$0.0140` | **`$0.2062`** |
| [exp_15_personalization_ablation_raw.jsonl](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/exp_15_personalization_ablation_raw.jsonl) | 240 (0) | 302,295 | 307,160 | 565,954 | `$2.2735` | `$0.1680` | **`$2.4415`** |
| **Tổng cộng** | **260 (0)** | **327,478** | **333,001** | **613,973** | **`$2.4657`** | **`$0.1820`** | **`$2.6477`** |

*\*Script ghi đầy đủ token của gen (`gen_tokens`), nhưng không lưu token của blind judge trên từng dòng jsonl; chi phí judge được ước tính theo ~1,500 input / ~100 output tokens × 260 calls.*

---

## 3. Tầng 3 — Hiệu quả học tập thật trên người dùng thật

### 3.1. Hiện trạng dữ liệu người dùng thật
- **KHÔNG CÓ DỮ LIỆU NGƯỜI DÙNG THẬT** trong repository hay cơ sở dữ liệu kiểm toán hiện tại. Mọi đánh giá ở Tầng 2 đều dùng persona tổng hợp + blind LLM judge.
- Như chính [ai-harness-runtime.md:49-50](file:///Users/vuthang/Documents/FocusFlow/docs/engineering/ai-harness-runtime.md#L49-L50) đã khẳng định: *latency, cost, và memory precision từ phản hồi learner không được suy diễn từ CI/offline eval mà phải lấy từ staging/production telemetry*.

### 3.2. Thiết kế đo lường & Proxy Metrics cần thu thập khi triển khai Pilot/A-B

Để chứng minh cá nhân hóa thực sự cải thiện kết quả học tập (chứ không chỉ tăng điểm LLM judge), cần chạy **User-Level Randomized A/B Test** (phân nhóm theo `user_id`, tối thiểu 4–6 tuần, sau khi vá các bug Tầng 1):
- **Control**: `E_PROFILE_ONLY` (giữ `opt_session_minutes` + `estimation_bias_beta`, tắt `learner_memory_items` & `learner_concept_masteries` trong prompt).
- **Treatment**: Full Personalization (sau khi sửa BUG #1–#6).

| Nhóm chỉ số | Metric cụ thể | Nguồn bảng DB hiện có / cần bổ sung | Ý nghĩa & Tiêu chí thành công (Go/No-Go) |
|---|---|---|---|
| **1. Kết quả học tập (Primary)** | **Mastery Delta** ($\Delta\text{mastery}$ giữa lần Prove Mode đầu và lần Prove Mode tiếp theo trên cùng/liên quan concept) | `milestone_proofs` (`score`, `submitted_at`), `learner_concept_masteries` (`mastery_score`, `evidence_count`) | Treatment có $\Delta\text{mastery}$ cao hơn Control có ý nghĩa thống kê ($p < 0.05$). |
| **2. Hiệu chuẩn nhận thức (SRL)** | **Calibration Error Delta** ($\|\text{confidence} - \text{score}/100\|$) & tỷ lệ **Illusion of Competence** | `milestone_proofs` (`confidence`, `score`) | Giảm tỷ lệ ảo tưởng năng lực (confidence ≥ 80% nhưng score < 60%). |
| **3. Khả năng hoàn thành (Adherence)** | **Task Completion Rate**, **Session Early-Stop Rate**, **Overdue Rate** | `tasks`, `study_sessions` (`status`, `actual_minutes`), `schedule_blocks` | Không giảm adherence; kỳ vọng tăng tỷ lệ hoàn thành đúng phiên khi `opt_session_minutes` + `peak_productivity_slots` được tôn trọng. |
| **4. Giữ chân người học (Retention)** | **D7 / D28 Active Study Retention** (có ≥1 `COMPLETED` session trong tuần 2 và tuần 4) | `study_sessions` | Treatment ≥ Control (không gây mệt mỏi/overload). |
| **5. Chất lượng Memory (Guardrail)** | **Memory Precision** (`CONFIRMED / (CONFIRMED + REJECTED)`), **Edit Rate**, **Hallucinated/Stale Memory Rate** | `learner_memory_items` (`status`, `epistemic_level`, `updated_at`) | Precision ≥ 80% trên các item người dùng tương tác; tỷ lệ reject < 15%. |
| **6. Hiệu quả chi phí (Guardrail)** | **Cost per Active Learner / Week** & **P95 Latency** | `workflow_runs`, `workflow_step_executions`, `ai_usage_logs` | Token tăng thêm từ `[USER_CONTEXT]` nằm trong ngưỡng ngân sách (hiện chỉ ~150–250 tokens/call). |

---

## 4. Hạn chế của đợt kiểm toán này

1. **Ablation Tầng 2 mới đánh giá trên `TASK_DECOMPOSITION` (Task Decomposer)**, chưa chạy ablation riêng cho `GOAL_CLARIFICATION` và `MILESTONE_PLANNING` (tuy nhiên Tầng 1 đã chứng minh BUG #1, #2, #3, #6 ảnh hưởng giống hệt nhau lên cả 3 stage vì đều gọi `RoadmapContextBuilder.assemble_harness_context`).
2. **8 persona tổng hợp** là đủ để phát hiện hiệu ứng lớn (`time_fit`, `preference_fit`, `overall` của `D_UPPER`), nhưng chưa đủ power thống kê cho hiệu ứng nhỏ (~0.05–0.15 điểm) hoặc các lĩnh vực đặc thù ngoài 8 chủ đề thử nghiệm.
3. **Blind LLM Judge dùng model cùng họ Gemini** (`gemini-3.8-flash-low` chấm output của `gemini-3.8-flash-medium`), dù đã tách prompt và che điều kiện; chưa có human rater (giáo viên/người học thật) chấm chéo.
4. **Chi phí judge được ước tính** (~$0.18 tổng) vì script không ghi `judge_tokens` từng dòng.

---

## 5. Đề xuất sửa chữa theo thứ tự ưu tiên (Actionable Roadmap)

1. **P0 — Vá BUG #1 (Rớt 100% `concept_masteries`)**: Trong [roadmap_context_builder.py:710-727](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/roadmap_context_builder.py#L710-L727), đọc `getattr(mastery, "concept_id", "") or getattr(mastery, "concept_key", "")` (hoặc chuẩn hóa tên field trên `ConceptMasterySnapshotDTO`), đồng thời thêm unit test regression truyền đúng `ConceptMasterySnapshotDTO` thực (không dùng dict giả) vào `assemble_harness_context`.
2. **P0 — Vá BUG #2 & #3 (Giải mã tên khái niệm & giữ `bottleneck`)**:
   - Khi ghi Prove Mode ([intelligence.py:551-576](file:///Users/vuthang/Documents/FocusFlow/backend/src/evaluation/application/use_cases/intelligence.py#L551-L576)), ghi kèm tên milestone và `required_concepts` (ví dụ `concept_key="concept:<slug>"` hoặc lưu `concept_name` vào `value`) thay vì chỉ UUID mù.
   - Trong [learner_profile_query_adapter.py:84-87](file:///Users/vuthang/Documents/FocusFlow/backend/src/account/infrastructure/adapters/learner_profile_query_adapter.py#L84-L87), serialize cả `summary` lẫn `bottleneck` cho `WEEKLY_REVIEW` (không cắt bỏ `bottleneck`).
3. **P1 — Xây dựng nguồn ghi `PREFERENCE` thật + hướng dẫn trong System Prompt (Vá BUG #4 & #6)**:
   - Cho phép người học khai báo/lưu `EXPLICIT` preference (ví dụ qua onboarding/clarification answers hoặc endpoint `POST /learner-memory`), vì Tầng 2 chứng minh `PREFERENCE` là động lực lớn nhất (`+0.792` `preference_fit`, `+0.500` `overall`).
   - Bổ sung chỉ thị ngắn gọn trong [roadmap_skills.py](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/services/roadmap_skills.py) hướng dẫn LLM đọc `[USER_CONTEXT]` (`active_memories`, `concept_masteries`) để ưu tiên củng cố khái niệm có `mastery_score < 0.6` và chọn `task_type`/phong cách phù hợp sở thích.
   - Đồng bộ hóa rule `observed_dimensions` tại [clarification_use_cases.py:927-936](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/application/use_cases/clarification_use_cases.py#L927-L936) với `category`/`memory_key` thực tế của các writer.
4. **P2 — Kích hoạt `peak_productivity_slots` & đồng nhất cold-start default (Vá BUG #5)**:
   - Sử dụng `peak_productivity_slots` để ưu tiên gán task nặng (`PRACTICE`/`PROJECT`) vào khung giờ năng suất cao trong [spatio_temporal_engine.py:3097](file:///Users/vuthang/Documents/FocusFlow/backend/src/planning/domain/services/spatio_temporal_engine.py#L3097).
   - Đồng nhất `opt_session_minutes` mặc định cold-start giữa `AggregateSrlProfileUseCase` (25p) và `LearnerProfileQueryAdapter` (45p).
5. **P2 — Gỡ hoặc triển khai thật `INFERRED` / `EVIDENCED_TAKEAWAY`**:
   - Nếu chưa làm pipeline trích xuất `INFERRED` memory từ chuỗi session/reflection trong giai đoạn hiện tại, ghi rõ phạm vi trong [ai-harness-runtime.md](file:///Users/vuthang/Documents/FocusFlow/docs/engineering/ai-harness-runtime.md) thay vì để dead code gây hiểu nhầm.
