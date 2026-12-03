# Báo cáo Kiểm chứng Stress Test Lộ trình Dài & Durable Checkpoint Resume bằng LLM Thật (`exp_18`)

- **Ngày thực hiện:** `2026-11-28T06:24:02Z` – `2026-11-28T06:32:37Z`
- **Phạm vi kiểm chứng:** Chạy trực tiếp trên code sản phẩm FocusFlow sau khi triển khai **Adaptive Multi-Wave Pipeline** (`concurrency=6`, `calculate_multi_wave_pipeline_budget` `55s..300s`, Quota TTL động + heartbeat, Durable Checkpoint Resume). **0 chỉnh sửa** `backend/src/`, `backend/tests/`, `frontend/`, và `.env`.
- **Cấu hình sản phẩm đang chạy:**
  - `ai_decomposer_max_concurrency = 6`, `ai_max_concurrent_llm_requests = 6`
  - `ai_sse_pipeline_timeout_seconds = 55.0s`, `ai_multi_wave_extra_seconds_per_wave = 42.0s`, `ai_multi_wave_max_pipeline_timeout_seconds = 300.0s`
  - `ai_task_decomposer_timeout_seconds = 36.0s`, `ai_proposal_finalize_reserve_seconds = 6.0s`, `enable_tier3_judge = False`
  - Model routing sản phẩm: `gemini-3.8-flash-medium` (cấu hình chính) / `gemini-3.8-flash-low` (stage `low` của `TASK_DECOMPOSER_SKILL` và `MILESTONE_PLANNER_SKILL`)
- **Đơn giá quy đổi:** `$0.30 / 1M prompt tokens`, `$2.50 / 1M output+thinking tokens`.
- **Ngân sách:** Trần cứng `$3.00 USD`, ngưỡng dừng an toàn `$2.90 USD`.
  - **Chi phí sạch 3 bài kiểm chứng cuối:** **`$0.38077`** (Bài 1: `$0.17068`, Bài 2: `$0.15086`, Bài 3: `$0.05923`).
  - **Tổng chi phí API thực chi toàn thí nghiệm (tính cả 1 lượt chạy lại Bài 2 & 3 do lỗi tên trường DTO trong script đo kiểm):** **`$0.59329` / `$3.00`** (`19.8%` trần ngân sách).
- **Mã nguồn & dữ liệu lưu trữ:** [exp_18_long_roadmap_stress.py](file:///Users/vuthang/Documents/FocusFlow/scripts/experiments/exp_18_long_roadmap_stress.py), [results.json](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/exp_18_long_roadmap/results.json), [budget.json](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/exp_18_long_roadmap/budget.json), [unseen_18_goals.jsonl](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/exp_17_unseen/unseen_18_goals.jsonl)

---

## 0. Kết luận Điều hành (Executive Summary)

| Bài kiểm chứng | Mục tiêu | Kết quả thực đo | Tỉ lệ lỗi cứng (Tier 1/2, Cov, DAG, Pedagogy) | Ngân sách / Thời gian thực đo | Chi phí sạch (USD) |
|---|---|---|---:|---|---:|
| **Bài 1 — Tái kiểm 4 ca TIMEOUT ở `exp_17`** | `4/4` delivered, `0%` timeout | **`4/4` delivered & applied (`100%`)**, **`0%` timeout** | **`0/107` tasks (`0.00%`)** | Budget `55.0s` / Decomposer **`15.33s–28.57s`** (trước đó `49.01s–49.02s TIMEOUT`) | **`$0.17068`** |
| **Bài 2 — Stress Test Siêu Dài (`12` & `16` milestones)** | `2/2` delivered, `0%` timeout | **`2/2` delivered (`100%`)**, **`0%` timeout** (`53` + `68` = **`121` tasks**) | **`0/121` tasks (`0.00%`)** | 12m: **`37.99s / 97.0s`** (`+59.01s` dư); 16m: **`46.44s / 139.0s`** (`+92.56s` dư) | **`$0.15086`** |
| **Bài 3 — Durable Checkpoint Resume (`12` milestones, Redis thật)** | Dừng sạch `6/12`, resume `6/12` từ cache (`0` token `#1..#6`), `0` lỗi cứng | **Lượt 1:** `MilestoneDecompositionTimeoutError(6/12, resumable=True)`, `6` key Redis<br>**Lượt 2:** **`6/12` `from_checkpoint=True` (`0.04s`)**, **`0` calls / `0` tokens cho `#1..#6`**, **`6` calls cho `#7..#12`** | **`0/53` tasks (`0.00%`)** | Lượt 1: **`17.85s`** (`#1..#6`); Lượt 2 resume: **`17.17s`** (`-54.8%` so với chạy lạnh `37.99s`) | **`$0.05923`** |

---

## 1. Bài 1 — Tái kiểm 4 ca từng TIMEOUT ở `exp_17` (E2E)

Chạy đầy đủ luồng sản phẩm: `Clarification Memory Extraction` → `ExecuteMilestoneGenerationUseCase` (Milestone Planner + Effort Allocator + Adaptive Milestone Validation + Milestone Pedagogy Linter) → `ApproveMilestonesUseCase` → `ExecuteScheduleProposalGenerationUseCase` (`MilestoneScopedTaskDecomposer`, `concurrency=6`, `calculate_multi_wave_pipeline_budget`, `enable_tier3_judge=False`) → `ApplyScheduleProposalUseCase`, sau đó hậu kiểm độc lập bằng Tier 1 + Tier 2 + Coverage + Adaptive MS + DAG + Pedagogy Linter.

### 1.1. So sánh trực tiếp `exp_17` (trước sửa) vs `exp_18` (sau Adaptive Multi-Wave)

| Kịch bản (`unseen_18_goals.jsonl`) | Mode | Kết quả `exp_17` (cũ: `conc=5`, `budget=55s`) | Kết quả `exp_18` (`conc=6`, Multi-Wave) | Milestones (`exp_18`) | Waves / Budget | `decomposer_wall_s` (`exp_17` → `exp_18`) | Tổng `wall_s` (`exp_17` → `exp_18`) | Tasks / Blocks | Lỗi cứng | Calls (`MS+DEC`) | Prompt / Output tokens | Chi phí (USD) |
|---|---|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| `U03_PG_INTERNALS_MVCC_B` | `MODE_B` | **TIMEOUT** ở `#6` (`49.02s`) | **DELIVERED + APPLIED** | 6 | 1 / `55.0s` | `49.02s` → **`15.33s`** (`-68.7%`) | `75.90s` → **`61.93s`** | 24 / 33 | **0** | 8 (`2+6`) | 34,553 / 13,513 | `$0.04415` |
| `U04_CPP20_LOW_LATENCY_A` | `MODE_A` | **TIMEOUT** ở `#6` (`49.02s`) | **DELIVERED + APPLIED** | 5 | 1 / `55.0s` | `49.02s` → **`25.03s`** (`-48.9%`) | `75.77s` → **`46.95s`** | 27 / 49 | **0** | 6 (`1+5`) | 24,845 / 12,564 | `$0.03886` |
| `U07_VN_CONSTITUTIONAL_LAW_A` | `MODE_A` | **TIMEOUT** ở `#7` (`49.01s`) | **DELIVERED + APPLIED** | 6 | 1 / `55.0s` | `49.01s` → **`19.54s`** (`-60.1%`) | `77.03s` → **`41.61s`** | 30 / 31 | **0** | 7 (`1+6`) | 28,576 / 13,720 | `$0.04287` |
| `U08_MACROECONOMICS_POLICY_B` | `MODE_B` | **TIMEOUT** ở `#6` (`49.01s`) | **DELIVERED + APPLIED** | 6 | 1 / `55.0s` | `49.01s` → **`28.57s`** (`-41.7%`) | `74.04s` → **`50.68s`** | 26 / 38 | **0** | 8 (`1+7`) | 33,952 / 13,845 | `$0.04480` |
| **Tổng / Trung bình (4 ca)** | — | **0/4 delivered (100% TIMEOUT)** | **4/4 delivered & applied (0% TIMEOUT)** | **5.75** | 1 / `55.0s` | `49.02s` → **`22.12s`** (`-54.9%`) | `75.69s` → **`50.29s`** | **107 / 151** | **0 (0.00%)** | **29** | **121,926 / 53,642** | **`$0.17068`** |

### 1.2. Phân tích cơ chế & Ghi nhận trung thực ở Bài 1

1. **Nguyên nhân gốc rễ ở `exp_17` đã được triệt tiêu:** Ở `exp_17`, trần cứng `55s` trừ `6s` finalization reserve để lại đúng **`49.0s`** cho toàn bộ bước phân rã; khi `concurrency=5`, mọi lộ trình có `6` hoặc `7` milestones đều bị đẩy sang **2 waves** nên milestone `#6` hoặc `#7` đụng trần `49.01s–49.02s`. Khi nâng `concurrency=6`, cả 3 ca sinh đúng 6 milestones (`U03`, `U07`, `U08`) đều hoàn tất trong **1 wave duy nhất**, kéo `decomposer_wall_s` xuống còn **`15.33s–28.57s`** (còn dư `26.4s–39.7s` headroom ngay cả khi `U08` có 1 local retry ở decomposer).
2. **Minh bạch về biến thiên của Milestone Planner:** Do Milestone Planner là LLM không tất định, ở lần tái kiểm này `U04` sinh `5` milestones (so với `6` ở `exp_17`) và `U07` sinh `6` milestones (so với `7` ở `exp_17`). Nhánh multi-wave thực thụ (`2` waves và `3` waves) cho lộ trình `> 6` milestones được kiểm chứng trực tiếp và khắt khe hơn ở **Bài 2** (`12` và `16` milestones) và **Bài 3** (`12` milestones).
3. **An toàn ràng buộc cứng & Apply:** Cả `4/4` ca đều đạt `VERIFIED_FEASIBLE`, `unscheduled_count = 0`, `dag_acyclic = True`, `prereq_ordered = True`, `sensitive_split_count = 0`, `ApplyScheduleProposalUseCase` chuyển trạng thái sang `APPLIED` thành công, **`0` lỗi cứng** trên mọi cổng kiểm định và **`0` cảnh báo sư phạm**.

---

## 2. Bài 2 — Stress Test Siêu Dài: `12 Milestones` (2 Waves) & `16 Milestones` (3 Waves)

Chạy trực tiếp qua `MilestoneScopedTaskDecomposer.decompose_and_validate(...)` với cấu hình sản phẩm mặc định (`max_concurrency=6`, `pipeline_timeout_seconds=None` để tự tính qua `calculate_multi_wave_pipeline_budget`, `enable_tier3_judge=False`), gắn callback `on_progress_callback` mô phỏng đúng logic heartbeat của `ExecuteScheduleProposalGenerationUseCase` (chỉ gia hạn khi `not from_checkpoint` và `total_count > 6`, throttle mỗi `20.0s`, gọi `extend_reservation_ttl(reservation_id, ttl_seconds=120)`).

### 2.1. Cấu hình 2 Lộ trình Siêu Dài

- **`L12_DISTRIBUTED_SYSTEMS` (`12 milestones`, 2 waves, 6 tháng `2026-11-02 → 2027-05-03`):** *"Full-Stack Distributed Systems Engineer — Go, PostgreSQL, Kafka, Kubernetes & Observability"*. `MODE_A` (90p T2–T6, 150p T7, nghỉ CN = 10h/tuần). Quỹ giờ khả dụng `15,690` phút vs tổng nỗ lực 12 milestones `4,680` phút (`360–420` phút/milestone).
- **`L16_AI_SYSTEMS_ML_ENG` (`16 milestones`, 3 waves, 9 tháng `2026-11-02 → 2027-08-02`):** *"Chinh phục AI Systems & Production ML Engineering từ Toán nền tảng tới LLM Serving"*. `MODE_B` (tối T2/T3/T5/T6 `19:30–21:30`, sáng T7 `09:00–12:00`, sáng CN `09:00–11:00`, nghỉ T4 = 13h/tuần). Quỹ giờ khả dụng `30,540` phút vs tổng nỗ lực 16 milestones `6,180` phút (`360–420` phút/milestone).

### 2.2. Kết quả đo kiểm thực tế Bài 2

| Chỉ số | `L12_DISTRIBUTED_SYSTEMS` (12 milestones) | `L16_AI_SYSTEMS_ML_ENG` (16 milestones) | Tổng / Đánh giá |
|---|---:|---:|---|
| **Planning Mode / Thời hạn** | `MODE_A` / 6 tháng | `MODE_B` / 9 tháng | Phủ cả `MODE_A` & `MODE_B` |
| **Delivered / Timeout** | **DELIVERED** (`0` timeout) | **DELIVERED** (`0` timeout) | **`2/2` (`100%`), `0%` timeout** |
| **Concurrency / Số waves** | `6` / **2 waves** | `6` / **3 waves** | Đúng công thức `ceil(N/6)` |
| **`computed_budget_s` / Init Quota TTL** | **`97.0s`** / `157s` | **`139.0s`** / `199s` | `55 + 42*(waves-1)` |
| **`decomposer_wall_s` (thực đo)** | **`37.99s`** (`39.2%` budget) | **`46.44s`** (`33.4%` budget) | **Dư `+59.01s` và `+92.56s`** |
| **Tổng số task / deps / schedule blocks** | **53 tasks** / 58 deps / 64 blocks | **68 tasks** / 73 deps / 75 blocks | **121 tasks**, **139 blocks** |
| **Tổng phút task vs nỗ lực milestone** | `4,680m` / `4,680m` (`100.0%`) | `6,165m` / `6,180m` (`99.76%`) | Khớp chính xác nỗ lực |
| **Unscheduled tasks / Feasibility** | `0` / `VERIFIED_FEASIBLE` | `0` / `VERIFIED_FEASIBLE` | Xếp lịch trọn vẹn 100% |
| **Lỗi cứng (Tier 1/2, Cov, DAG, Pedagogy)** | **`0` (`0.00%`)** | **`0` (`0.00%`)** | **`0/121` (`0.00%`)** |
| **Local validation retries tự sửa** | `0` | `2` (`MILESTONE_TASK_EFFORT_MISMATCH`, `AI_TASK_DURATION_OUT_OF_BOUNDS`) | **2/2 tự sửa thành công ở vòng 1** |
| **LLM calls (OK / Tổng attempt)** | `12 OK` (`13` attempts — 1 transient retry 0-token) | `18 OK` (`16` chính + `2` local retries) | **`30` OK calls** |
| **Prompt / Output (+Thinking) tokens** | `41,648` / `18,871` (`0` thinking) | `76,151` / `27,337` (`0` thinking) | `117,799` / `46,208` |
| **Chi phí thực tế (USD)** | **`$0.05967`** | **`$0.09119`** | **`$0.15086`** |
| **Số lần `on_progress` callback kích hoạt** | **`12 / 12`** | **`16 / 16`** | Đủ 100% từng cột mốc |
| **Số lần Quota TTL heartbeat kích hoạt (`>=20s` throttle)** | **`2`** (tại `12.79s` & `37.95s`) | **`2`** (tại `13.18s` & `39.14s`) | Gia hạn `+120s` đúng nhịp |

### 2.3. Điểm sáng kiến trúc quan sát được ở Bài 2

- **Work-stealing pool hiệu quả vượt kỳ vọng:** Ở `16 milestones` (3 waves), dù có **2 milestone kích hoạt local retry Tier 1** (`AI_TASK_DURATION_OUT_OF_BOUNDS` và `MILESTONE_TASK_EFFORT_MISMATCH`), toàn bộ 16 milestones (18 LLM calls + merge + deterministic scheduling 75 blocks + toàn bộ Tier 1/2/Coverage/Pedagogy) vẫn kết thúc chỉ trong **`46.44s`**, còn dư tới **`92.56s`** dưới trần động `139.0s` (gấp 3 lần tốc độ cần thiết).
- **Không một lỗi ràng buộc cứng nào lọt ra ngoài ở quy mô 68 tasks / 73 dependencies:** Toàn bộ liên kết phụ thuộc xuyên 16 milestones (`dag_acyclic = True`, `prereq_ordered = True`), không tách đôi task không thể chia (`sensitive_split_count = 0`), và `0` vi phạm sư phạm cục bộ lẫn toàn cục.

---

## 3. Bài 3 — Kiểm chứng Durable Checkpoint Resume thật trên `12 Milestones`

- **Checkpoint Store sử dụng:** **`RedisMilestoneCheckpointStore`** kết nối tới **Redis thật** đang chạy tại `redis://localhost:6379/0` (prefix riêng `ff:exp18:resume_test:`, `is_durable = True`, đã dọn sạch key trước và sau kiểm thử).
- **Cách cô lập tính bền vững (chống hit bộ nhớ RAM cục bộ):** Sau khi Lượt 1 kết thúc, script đóng hẳn client `store_run1` và khởi tạo **một instance `RedisMilestoneCheckpointStore` mới hoàn toàn (`store_run2`)** với `_memory_fallback` trống rỗng cho Lượt 2 — chứng minh 100% các checkpoint `#1..#6` ở Lượt 2 được đọc bền vững từ Redis chứ không phải từ RAM trong tiến trình.

### 3.1. Kết quả đối chiếu Lượt 1 (Gián đoạn giữa chừng) vs Lượt 2 (Resume từ Redis)

| Chỉ số | Lượt 1 — Gián đoạn nhân tạo từ `#7..#12` | Lượt 2 — Resume ngay từ Redis (không lỗi) | Tổng hợp (Lượt 1 + Lượt 2) / Kỳ vọng |
|---|---|---|---|
| **Kết quả thực thi** | Ném đúng **`MilestoneDecompositionTimeoutError`** | **DELIVERED (`100%`)** | Dừng sạch & tiếp tục thành công |
| **Metadata ngoại lệ / Trạng thái** | `completed_milestones=6`, `total_milestones=12`, `failed_milestone_sequence=7`, `resumable=True` | `error = None`, `feasibility_verdict = VERIFIED_FEASIBLE` | Khớp 100% đặc tả |
| **Số key bền vững trong Redis** | **`6` keys** (`ff:exp18:resume_test:*`) | **`12` keys** sau khi hoàn tất (rồi dọn sạch) | Lưu đúng từng milestone hoàn tất |
| **Milestones `from_checkpoint=True`** | `0 / 6` | **`6 / 12`** (`#1, #2, #3, #4, #5, #6` — tải trong **`0.02s–0.04s`**!) | Kỳ vọng **`6/12`** — **ĐẠT 100%** |
| **Milestones sinh mới bằng AI** | `6` (`#1..#6`) | **`6 / 12`** (`#7, #8, #9, #10, #11, #12`) | Chỉ chạy phần còn thiếu |
| **LLM calls cho `#1..#6`** | `6 OK` (`8` attempts gồm 2 transient retries 0-token) | **`0` calls** | Kỳ vọng **`0`** — **ĐẠT 100%** |
| **Prompt / Output tokens cho `#1..#6`** | `20,824` / `8,766` | **`0` / `0`** (ghi **`6`** bản ghi `usage_source="CACHE"` vào Quota) | Kỳ vọng **`0`** — **ĐẠT 100%** |
| **LLM calls cho `#7..#12`** | `0` (bị `MidflightTimeoutLLMProvider` ngắt bằng `TimeoutError`) | **`6` OK calls** (`#7..#12`) | Không chạy thừa bất kỳ call nào |
| **Prompt / Output tokens tổng lượt** | `20,824` / `8,766` | `20,862` / `9,925` | Tổng 2 lượt: `41,686` / `18,691` |
| **Thời gian tường (`wall_s`)** | **`17.85s`** | **`17.17s`** (**nhanh hơn `54.8%`** so với chạy lạnh `37.99s` ở Bài 2) | Tổng 2 lượt: `35.02s` |
| **Chi phí (USD)** | **`$0.02816`** | **`$0.03107`** | **Tổng `$0.05923`** (vs `$0.05967` chạy 1 lần ở Bài 2 — **0% lãng phí!**) |
| **Kiểm định cuối (Tier 1/2, Cov, DAG, Pedagogy)** | — | **53 tasks, 57 deps, 64 blocks, `4,680m`, `0` unscheduled, `0` lỗi cứng (`0.00%`)** | **Vượt qua 100% cổng kiểm định** |

### 3.2. Bằng chứng Timeline tải Checkpoint tức thì trong Lượt 2

Trong Lượt 2 (`run2_resumed.progress_events` tại [results.json](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/exp_18_long_roadmap/results.json#L786-L871)):
- `0.02s–0.04s`: Toàn bộ 6 milestone `#1, #5, #3, #2, #4, #6` báo hoàn thành ngay lập tức với `from_checkpoint: true`.
- `13.37s–17.13s`: Toàn bộ 6 milestone `#8, #12, #11, #9, #7, #10` hoàn thành song song trong **1 wave duy nhất** (`concurrency=6`) với `from_checkpoint: false`.
- `17.17s`: Hợp nhất namespace toàn cục, kiểm định Tier 1 + Tier 2 + Coverage + Pedagogy Linter và xếp lịch tất định `64` blocks (`0` lỗi cứng).

---

## 4. Theo dõi Ngân sách & Tính Toàn vẹn Thực nghiệm

| Hạng mục (`budget.json`) | LLM Calls (OK) | Prompt Tokens | Output + Thinking Tokens | Chi phí (USD) |
|---|---:|---:|---:|---:|
| **Bài 1 — Tái kiểm 4 ca TIMEOUT `exp_17`** | 29 | 121,926 | 53,642 | `$0.17068` |
| **Bài 2 — Stress Test `12` & `16` milestones** | 30 | 117,799 | 46,208 | `$0.15086` |
| **Bài 3 — Durable Checkpoint Resume (`12` milestones)** | 12 | 41,686 | 18,691 | `$0.05923` |
| *Cộng chi phí sạch 3 bài kiểm chứng cuối* | *71* | *281,411* | *118,541* | **`$0.38077`** |
| *Lượt chạy đầu Bài 2 & 3 (hủy do lỗi tên thuộc tính `proposal_data` → `validated_proposal_data` trong script đo kiểm)* | *42* | *159,250* | *65,897* | *`$0.21252`* |
| **Tổng chi phí thực chi toàn bộ `exp_18`** | **113** | **440,661** | **184,438** | **`$0.59329` / `$3.00`** |

- **Tính toàn vẹn mã nguồn:** Không chỉnh sửa bất kỳ file nào trong `backend/src/`, `backend/tests/`, `frontend/`, hay `.env`. Không in/lưu API key vào log hay file kết quả.
- **Trạng thái Redis sau thí nghiệm:** Đã dọn sạch toàn bộ khóa tạm `ff:exp18:*` trên Redis cục bộ sau khi hoàn tất xác minh.
