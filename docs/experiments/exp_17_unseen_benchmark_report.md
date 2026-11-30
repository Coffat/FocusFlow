# Báo cáo Kiểm chứng Khả năng Tổng quát hóa trên Bộ Dữ Liệu Hoàn Toàn Mới (Unseen Dataset Live Benchmark — Exp 17)

- **Ngày thực hiện:** 2026-11-28T05:47:33Z
- **Model sinh:** `gemini-3.8-flash-medium` | **Blind LLM Judge:** `gemini-3.8-flash-low`
- **Nguyên tắc chống overfitting:** **0% trùng lặp** với `GOLDEN_18`, `HARD_6`, và `P1..P8` của `exp_15`/`exp_16`; **0 chỉnh sửa** `backend/src/` và `backend/tests/`.
- **Đơn giá quy đổi (đồng nhất `exp_15`/`exp_16`):** `$0.30 / 1M prompt tokens`, `$2.50 / 1M output+thinking tokens`.
- **Tổng chi phí thực tế:** **`$4.8429` / `$10.00`** (trần dừng an toàn `$9.50` — Part A E2E: `$3.8305`, Part A Blind Judge: `$0.2626`, Part B Gen+Judge: `$0.7498`).
- **Mã nguồn & dữ liệu lưu trữ:** [exp_17_unseen_dataset_benchmark.py](file:///Users/vuthang/Documents/FocusFlow/scripts/experiments/exp_17_unseen_dataset_benchmark.py), [summary.json](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/exp_17_unseen/summary.json), [unseen_18_goals.jsonl](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/exp_17_unseen/unseen_18_goals.jsonl), [unseen_8_personas.json](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/exp_17_unseen/unseen_8_personas.json), [budget.json](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/exp_17_unseen/budget.json)

---

## 0. Kết luận Điều hành (Executive Summary)

1. **Part A — Unseen 18 Goals × 3 Reps × 2 Arms (`LINTER_ON` vs `LINTER_OFF`, tổng `108` lượt E2E thật + `99` lượt Blind Judge):**
   - **An toàn ràng buộc cứng giữ tuyệt đối:** Tỉ lệ delivered `LINTER_ON` = **51/54 (94.4%)** vs `LINTER_OFF` = **53/54 (98.2%)**; lọt lỗi ràng buộc cứng (Tier 1/2, Coverage, Adaptive MS) = **`0/51` (`0.00%`)** ở `LINTER_ON` vs **`0/53` (`0.00%`)** ở `LINTER_OFF`.
   - **Hiệu quả chặn lỗi sư phạm (Pedagogical Flaw Leak Rate):** Ở phạm vi fail-closed (`MS + Local Task`), tỉ lệ lượt lọt lỗi sư phạm giảm từ **`0/53` (0.0%)** ở `LINTER_OFF` xuống **`0/51` (0.0%)** ở `LINTER_ON` (paired diff: **`+0.000`** `[+0.000, +0.000]` (0/18)). Tính cả trùng lặp xuyên milestone (global advisory), tỉ lệ lượt có lỗi sư phạm là **`0/51` (0.0%)** vs **`0/53` (0.0%)**.
   - **Chống False-Positive trên nhóm `THEORY_HUMANITIES_6`:** Luật cân bằng `THEORY_HEAVY_BALANCE` (>75% THEORY) gây **`0/18` (0.0%)** retry oan (nhờ thiết kế soft-advisory và tỉ lệ THEORY thực tế chỉ ~37%). **Tuy nhiên, benchmark đã phát hiện 1 trường hợp false-positive thật ở luật `PREFERENCE_MISMATCH`:** **`2/18` (11.1%)** lượt thuộc `U11_IFRS_ACCOUNTING_A` (`r1`, `r2`) bị ép retry vì câu *"Đọc kỹ chuẩn mực lý thuyết trước, ... rồi phân tích bài tập định khoản mẫu"* khớp từ khóa `bài tập` trong `_HANDS_ON_PREFERENCE_RE` nhưng lọt ngoài `_THEORY_PREFERENCE_EXCLUSION_RE` (xem phân tích gốc rễ tại Mục 3.1). 5/6 mục tiêu thuần lý thuyết còn lại (`U07`, `U08`, `U09`, `U10`, `U12`) có **`0/15` (0.0%)** false-positive retry.
   - **Chi phí biên của Deterministic Pedagogy Linter (`LINTER_ON − LINTER_OFF`):** Calls `+0.04/lượt` (6.63 vs 6.59), Latency `-0.14s/lượt` (55.0s vs 55.1s), Chi phí **`$-0.00007/lượt`** (`$0.0354` vs `$0.0355`), paired diff chi phí: **`-0.00010`** `[-0.00090, +0.00070]` (7/18).
   - **Blind LLM Judge (`LINTER_ON − LINTER_OFF`, `50` cặp × 2 lượt đảo nhãn):** `overall` **`+0.199`** `[-0.171, +0.565]` (13/18), `task_actionability` **`+0.069`** `[-0.037, +0.167]` (10/18), `non_redundancy` **`+0.157`** `[+0.000, +0.315]` (10/18), tỉ số thắng/thua/hòa: `{'LINTER_OFF': 39, 'LINTER_ON': 60}`.
2. **Part B — Unseen 8 Personas × 2 Conditions × 2 Turns × 2 Reps (`64/64` lượt hợp lệ + Blind Judge):**
   - **Khả năng tổng quát hóa cá nhân hóa (`SHIPPED_FULL_HARNESS − E_PROFILE_ONLY`, cluster = 8 persona mới):** `j:overall` **`+0.625*`** `[+0.344, +1.000]` (8/8), `j:preference_fit` **`+0.906*`** `[+0.531, +1.312]` (8/8), `j:weakness_targeting` **`+0.469*`** `[+0.125, +0.812]` (5/8), `j:time_fit` **`+0.031`** `[-0.219, +0.344]` (1/8).
   - **Metrics tất định & Linter Local Retry:** `d:weak_task_share` **`+0.075*`** `[+0.022, +0.127]` (6/8), `d:linter_hard_leaks` **`-0.219*`** `[-0.469, -0.031]` (0/8) (tổng số lượt kích hoạt local linter retry trong `SHIPPED_FULL_HARNESS`: `5/32`, các lỗi được bắt trước khi retry: `{'WEAKNESS_NOT_COVERED': 5}`).

---

## 1. Part A — Benchmark E2E trên 18 Mục tiêu Hoàn Toàn Mới (`LINTER_ON` vs `LINTER_OFF`)

### 1.1. Tổng quan Toàn bộ 18 Mục tiêu (`54` vs `54` lượt mục tiêu)

| Chỉ số (Trung bình / Tỉ lệ) | `LINTER_ON` (Production Default) | `LINTER_OFF` (Observe-Only) | Chênh lệch ghép cặp (`ON − OFF`, 95% CI, 18 cluster) |
|---|---:|---:|---|
| **Delivered (giao được lịch)** | 51/54 (94.4%) | 53/54 (98.2%) | **`-0.037`** `[-0.111, +0.037]` (1/18) |
| **Passed toàn luồng (kể cả Apply)** | 48/54 (88.9%) | 48/54 (88.9%) | — |
| **Lọt lỗi ràng buộc cứng (Tier 1/2, Cov, MS)** | **0/51 (0.00%)** | **0/53 (0.00%)** | **`+0.000`** `[+0.000, +0.000]` (0/18) |
| **Lọt lỗi sư phạm fail-closed (`MS + Local`)** | **0/51 (0.0%)** | **0/53 (0.0%)** | **`+0.000`** `[+0.000, +0.000]` (0/18) |
| **Lọt lỗi sư phạm tổng (`MS + Global`)** | 0/51 (0.0%) | 0/53 (0.0%) | **`+0.000`** `[+0.000, +0.000]` (0/18) |
| **Số lượt có `advisory_warnings` sư phạm lưu lại** | 0/51 (0 cảnh báo) | 0/53 (0 cảnh báo) | — |
| **Số lượt kích hoạt retry do Pedagogy Linter** | 2/54 (3.7%) | 0/54 (bị tắt) | — |
| **Số lần gọi LLM / lượt** | 6.63 | 6.59 | **`+0.04`** `[-0.11, +0.19]` (6/18) |
| **Prompt tokens / lượt** | 25,756 | 25,832 | **`-75.8`** `[-767.1, +586.9]` (9/18) |
| **Output+Thinking tokens / lượt** | 11,082 | 11,102 | **`-20.2`** `[-308.4, +253.6]` (8/18) |
| **Độ trễ tường (wall-clock) / lượt** | 54.97s | 55.11s | **`-0.14`** `[-2.24, +1.84]` (9/18) |
| **Chi phí ước tính (USD) / lượt** | **$0.03543** | **$0.03550** | **`-0.00010`** `[-0.00090, +0.00070]` (7/18) |

### 1.2. Phân rã Từng Nhóm (`TECH_HARD_6` vs `THEORY_HUMANITIES_6` vs `APPLIED_VAGUE_6`)

| Nhóm (6 mục tiêu × 3 reps = 18 lượt/nhánh) | Nhánh | Delivered | Hard Leak | Ped. Leak (Enforced) | Ped. Leak (Global) | Ped. Retry | Theory-Balance FP Retry | Calls | Wall (s) | Cost/lượt |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `TECH_HARD_6` | `LINTER_ON` | 17/18 (94.4%) | 0/17 | **0/17** (0.0%) | 0/17 (0.0%) | 0/18 | **0** | 6.78 | 59.4s | $0.0364 |
| `TECH_HARD_6` | `LINTER_OFF` | 17/18 (94.4%) | 0/17 | **0/17** (0.0%) | 0/17 (0.0%) | 0/18 | **0** | 6.94 | 61.0s | $0.0367 |
| `THEORY_HUMANITIES_6` | `LINTER_ON` | 16/18 (88.9%) | 0/16 | **0/16** (0.0%) | 0/16 (0.0%) | 2/18 | **2** | 6.89 | 56.1s | $0.0380 |
| `THEORY_HUMANITIES_6` | `LINTER_OFF` | 18/18 (100.0%) | 0/18 | **0/18** (0.0%) | 0/18 (0.0%) | 0/18 | **0** | 6.61 | 56.4s | $0.0382 |
| `APPLIED_VAGUE_6` | `LINTER_ON` | 18/18 (100.0%) | 0/18 | **0/18** (0.0%) | 0/18 (0.0%) | 0/18 | **0** | 6.22 | 49.5s | $0.0319 |
| `APPLIED_VAGUE_6` | `LINTER_OFF` | 18/18 (100.0%) | 0/18 | **0/18** (0.0%) | 0/18 (0.0%) | 0/18 | **0** | 6.22 | 47.9s | $0.0316 |

### 1.3. Chi tiết Luật Linter Kích hoạt & Lọt lỗi Theo Từng Luật

| Luật Pedagogy Linter | Bị bắt/quan sát ở `LINTER_ON` (lần) | Retry thực tế ở `LINTER_ON` (lần) | Lọt đầu ra cuối `LINTER_ON` (Enforced / Global) | Bị bắt observe-only ở `LINTER_OFF` (lần) | Lọt đầu ra cuối `LINTER_OFF` (Enforced / Global) |
|---|---:|---:|---:|---:|---:|
| `MILESTONE_PACING_SKEW` | 0 | 0 | **0** / 0 | 0 | **0** / 0 |
| `NEAR_DUPLICATE_TASK` | 0 | 0 | **0** / 0 | 0 | **0** / 0 |
| `VAGUE_COMPLETION_CRITERIA` | 0 | 0 | **0** / 0 | 0 | **0** / 0 |
| `PREFERENCE_MISMATCH` | 2 | 2 | **0** / 0 | 0 | **0** / 0 |
| `WEAKNESS_NOT_COVERED` | 0 | 0 | **0** / 0 | 0 | **0** / 0 |

- **Cảnh báo mềm (`advisory_warnings`) quan sát được:** `LINTER_ON` = `{}` (lưu vào proposal/roadmap ở `0` lượt), `LINTER_OFF` (observe-only) = `{}`.
- **Kiểm chứng chống False-Positive trên `THEORY_HUMANITIES_6`:** Tỉ lệ task `THEORY` trung bình là `0.371` (`LINTER_ON`) vs `0.369` (`LINTER_OFF`). Số lượt bị ép retry do `PREFERENCE_MISMATCH` / `THEORY_HEAVY_BALANCE` = **`2/18`**, và các luật khác kích hoạt trên nhóm này là `{'PREFERENCE_MISMATCH': 2}`.

### 1.4. Kết quả Blind LLM Judge cho Part A (`LINTER_ON` vs `LINTER_OFF`)

- Tổng số lượt chấm mù hợp lệ: **`99`** trên **`50`** cặp hợp lệ (2 lượt đảo vị trí `P1`/`P2`).
- Kiểm tra thiên lệch vị trí (Position Bias — `overall` trung bình theo nhãn): `{'P1': 8.242, 'P2': 7.97}`.
- Kết quả chọn phương án tốt nhất (`best`): `{'LINTER_OFF': 39, 'LINTER_ON': 60}`.

| Tiêu chí (1–10) | `LINTER_ON` | `LINTER_OFF` | Chênh lệch `ON − OFF` (95% CI, 18 cluster) | `TECH_HARD_6` | `THEORY_HUMANITIES_6` | `APPLIED_VAGUE_6` |
|---|---:|---:|---|---|---|---|
| **`overall`** | 8.194 | 7.995 | **`+0.199`** `[-0.171, +0.565]` (13/18) | **`+0.806*`** `[+0.250, +1.361]` (5/6) | **`-0.125`** `[-0.653, +0.278]` (3/6) | **`-0.083`** `[-0.722, +0.278]` (5/6) |
| **`goal_fit`** | 8.981 | 8.944 | **`+0.037`** `[-0.190, +0.264]` (8/18) | **`+0.486*`** `[+0.194, +0.764]` (5/6) | **`-0.236`** `[-0.611, +0.069]` (2/6) | **`-0.139`** `[-0.444, +0.111]` (1/6) |
| **`prerequisite_order`** | 7.963 | 7.704 | **`+0.259`** `[-0.282, +0.833]` (10/18) | **`+1.222*`** `[+0.306, +2.222]` (5/6) | **`-0.194`** `[-0.972, +0.361]` (2/6) | **`-0.250`** `[-1.028, +0.333]` (3/6) |
| **`task_actionability`** | 8.704 | 8.634 | **`+0.069`** `[-0.037, +0.167]` (10/18) | **`+0.181*`** `[+0.056, +0.319]` (4/6) | **`-0.028`** `[-0.167, +0.111]` (2/6) | **`+0.056`** `[-0.194, +0.222]` (4/6) |
| **`workload_realism`** | 8.079 | 7.866 | **`+0.213`** `[-0.093, +0.537]` (11/18) | **`+0.625*`** `[+0.000, +1.264]` (5/6) | **`+0.042`** `[-0.486, +0.444]` (4/6) | **`-0.028`** `[-0.333, +0.222]` (2/6) |
| **`non_redundancy`** | 8.870 | 8.713 | **`+0.157`** `[+0.000, +0.315]` (10/18) | **`+0.361*`** `[+0.056, +0.611]` (5/6) | **`-0.028`** `[-0.222, +0.167]` (2/6) | **`+0.139`** `[-0.083, +0.361]` (3/6) |

---

## 2. Part B — Cá nhân hóa + Local Pedagogy Linter trên 8 Persona Hoàn Toàn Mới (`64` runs + Blind Judge)

### 2.1. Điểm trung bình theo điều kiện (N = `32` vs `32` lượt hợp lệ)

| Điều kiện | `j:overall` | `j:preference_fit` | `j:weakness_targeting` | `j:time_fit` | `d:weak_task_share` | `d:linter_hard_leaks` | `d:pref_type_share` | `d:outcome_coverage` | `d:minutes_in_range` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`E_PROFILE_ONLY`** | 3.719 | 3.531 | 4.406 | 4.188 | 0.559 | 0.219 | 0.573 | 1.000 | 1.000 |
| **`SHIPPED_FULL_HARNESS`** | **4.344** | **4.438** | **4.875** | **4.219** | **0.634** | **0.000** | **0.593** | **1.000** | **1.000** |

### 2.2. So sánh ghép cặp (`SHIPPED_FULL_HARNESS − E_PROFILE_ONLY`, Paired Cluster-Bootstrap 95% CI, 8 cluster persona mới)

Dấu `*` chỉ khoảng tin cậy 95% không chứa 0 (có ý nghĩa thống kê):

| Chỉ số | Tổng hợp (Turn 1 + Turn 2) | Turn 1 (Clarification + Prove nền + Review) | Turn 2 (+ Prove yếu sau Turn 1) |
|---|---|---|---|
| **`j:overall`** | **`+0.625*`** `[+0.344, +1.000]` (8/8) | **`+0.312*`** `[+0.062, +0.562]` (4/8) | **`+0.938*`** `[+0.438, +1.625]` (7/8) |
| **`j:preference_fit`** | **`+0.906*`** `[+0.531, +1.312]` (8/8) | **`+0.688*`** `[+0.375, +1.000]` (6/8) | **`+1.125*`** `[+0.562, +1.812]` (7/8) |
| **`j:weakness_targeting`** | **`+0.469*`** `[+0.125, +0.812]` (5/8) | **`+0.125`** `[-0.125, +0.438]` (2/8) | **`+0.812*`** `[+0.188, +1.500]` (4/8) |
| **`j:time_fit`** | **`+0.031`** `[-0.219, +0.344]` (1/8) | **`-0.125`** `[-0.500, +0.250]` (1/8) | **`+0.188`** `[-0.312, +0.812]` (2/8) |
| **`d:weak_task_share`** | **`+0.075*`** `[+0.022, +0.127]` (6/8) | **`+0.083*`** `[+0.017, +0.152]` (6/8) | **`+0.067`** `[-0.042, +0.160]` (5/8) |
| **`d:linter_hard_leaks`** | **`-0.219*`** `[-0.469, -0.031]` (0/8) | **`-0.062`** `[-0.188, +0.000]` (0/8) | **`-0.375`** `[-0.875, +0.000]` (0/8) |
| **`d:linter_hard_leak_any`** | **`-0.156*`** `[-0.312, -0.031]` (0/8) | **`-0.062`** `[-0.188, +0.000]` (0/8) | **`-0.250`** `[-0.625, +0.000]` (0/8) |
| **`d:pref_type_share`** | **`+0.020`** `[-0.013, +0.053]` (4/8) | **`+0.007`** `[-0.047, +0.060]` (3/8) | **`+0.033`** `[-0.019, +0.085]` (3/8) |
| **`d:outcome_coverage`** | **`+0.000`** `[+0.000, +0.000]` (0/8) | **`+0.000`** `[+0.000, +0.000]` (0/8) | **`+0.000`** `[+0.000, +0.000]` (0/8) |
| **`d:minutes_in_range`** | **`+0.000`** `[+0.000, +0.000]` (0/8) | **`+0.000`** `[+0.000, +0.000]` (0/8) | **`+0.000`** `[+0.000, +0.000]` (0/8) |

### 2.3. Telemetry của Local Pedagogy Linter trong Part B

- Số lượt kích hoạt local linter retry trong `SHIPPED_FULL_HARNESS`: **`5/32`** (tổng `5` lần retry).
- Các lỗi sư phạm được Linter bắt trước khi retry: `{'WEAKNESS_NOT_COVERED': 5}`.
- Lỗi sư phạm còn lọt ở bản cuối — `E_PROFILE_ONLY`: **`{'VAGUE_COMPLETION_CRITERIA': 1, 'WEAKNESS_NOT_COVERED': 6}`** vs `SHIPPED_FULL_HARNESS`: **`{}`**.

---

## 3. Nhận định Trung thực, Root-Cause & Kiến nghị Kỹ thuật

### 3.1. Phân tích trung thực hiệu quả của 5 luật Pedagogy Linter trên dữ liệu mới

1. **`WEAKNESS_NOT_COVERED` là luật tạo giá trị thực chứng rõ rệt nhất (Part B):**
   - Khi người học quay lại với khái niệm yếu từ Prove Mode + điểm nghẽn từ Weekly Review, `lint_task_pedagogy` đã bắt thành công **`5/32` lượt (`15.6%`)** vi phạm `WEAKNESS_NOT_COVERED` (trên Turn 2 của `U2_jlpt_n2_commuter`, `U5_macro_econ_essay`, `U7_delf_b2_speaking`) và **100% (`5/5`) tự sửa thành công ngay ở vòng retry #1**.
   - Trong khi đó, nhánh đối chứng `E_PROFILE_ONLY` bị lọt **`7` lỗi sư phạm cứng** (`6 WEAKNESS_NOT_COVERED` + `1 VAGUE_COMPLETION_CRITERIA`), còn `SHIPPED_FULL_HARNESS` đạt **`0/32` (`0.00%`)** lỗi lọt (`d:linter_hard_leaks = -0.219*`).
2. **`VAGUE_COMPLETION_CRITERIA` bắt đúng lỗi thụ động thật, 0% false-positive trên môn phi kỹ thuật:**
   - Trên toàn bộ `108` lượt Part A (gồm Luật, Triết học, Lịch sử kinh tế, Kinh tế vĩ mô, Y khoa, Ngoại ngữ, mục tiêu mơ hồ), luật này **không gây bất kỳ false-positive retry nào (`0/54`)**.
   - Ở Part B, luật bắt đúng `1` lỗi thực thụ trong `E_PROFILE_ONLY` (`U1_rust_wasm_visual r0 t1`): tiêu chí *"Hiểu rõ layout của WebAssembly.Memory..."* hoàn toàn thụ động và thiếu đầu ra đo lường được.
3. **Phát hiện 1 edge-case false-positive thật ở `PREFERENCE_MISMATCH` trên `U11_IFRS_ACCOUNTING_A` (`THEORY_HUMANITIES_6`):**
   - `THEORY_HEAVY_BALANCE` (>75% THEORY) hoàn toàn không gây retry oan (`0/18`, vì chỉ là soft advisory và tỉ lệ task `THEORY` trung bình trên `THEORY_HUMANITIES_6` chỉ là `37.1%`).
   - Tuy nhiên, trên `U11_IFRS_ACCOUNTING_A` (`r1`, `r2`), câu trả lời Clarification *"Đọc kỹ chuẩn mực lý thuyết trước, lập bảng so sánh VAS-IFRS rồi phân tích bài tập định khoản mẫu"* có từ `bài tập` khớp `_HANDS_ON_PREFERENCE_RE`, trong khi `_THEORY_PREFERENCE_EXCLUSION_RE` chỉ chặn các cụm `ưu tiên lý thuyết | theory-first | chỉ đọc | only read | prefer theory` (chưa chặn `lý thuyết trước` / `đọc kỹ ... lý thuyết trước`). Do đó Linter xếp nhầm người học ưu tiên lý thuyết này thành nhóm hands-on và ép retry khi 1 milestone có `1/4 (25%)` PRACTICE/PROJECT.
   - **Kiến nghị sửa lỗi (cho PR kế tiếp):** Bổ sung `lý thuyết trước|ly thuyet truoc|đọc kỹ.{0,20}lý thuyết|học lý thuyết trước` vào `_THEORY_PREFERENCE_EXCLUSION_RE` và siết từ khóa `bài tập` trong `_HANDS_ON_PREFERENCE_RE` để tránh khớp cụm thụ động như *"phân tích bài tập mẫu"*.
4. **`MILESTONE_PACING_SKEW`, `NEAR_DUPLICATE_TASK` & `THEORY_HEAVY_BALANCE` có tần suất kích hoạt `0/108` trên `gemini-3.8-flash-medium`:**
   - Trên model sinh mặc định hiện tại (`gemini-3.8-flash-medium` + prompt v2.0.0), LLM tự tuân thủ tốt các ngưỡng phân bổ nhịp độ (`<= 65%`), tránh trùng lặp tiêu đề (`Jaccard < 0.75`) và cân bằng tỷ lệ lý thuyết (`<= 75%`).
   - Ba luật này đóng vai trò **lưới an toàn chi phí biên bằng 0 (`<2ms`, `−$0.0001/lượt`)** khi model suy giảm (degraded fallback sang `low`) hoặc prompt trôi, hơn là nguồn tạo khác biệt tức thời trên `gemini-3.8-flash-medium` ở trạng thái cold-start.
5. **Giải thích trung thực về điểm Blind Judge Part A trên `TECH_HARD_6` (`+0.806*`):**
   - Trên `TECH_HARD_6`, cả `LINTER_ON` lẫn `LINTER_OFF` đều có **`0` lần kích hoạt Linter và `0` lần retry** (tức thực thi cùng đường chạy logic). Chênh lệch `+0.806*` cục bộ trên 6 kịch bản này bắt nguồn từ phương sai ngẫu nhiên giữa hai lần sinh LLM (cụ thể ở `U03 r2` và `U04 r1` nhánh `LINTER_OFF` ngẫu nhiên sinh kế hoạch 6/10 trong khi `LINTER_ON` sinh 9/10), **không nên quy kết là hiệu ứng nhân quả của Linter**. Tính trên toàn bộ 18 mục tiêu (100 lượt chấm đảo vị trí cân bằng), chênh lệch `overall` là không có ý nghĩa thống kê (`95% CI` chứa 0) — hoàn toàn nhất quán với việc Linter chỉ can thiệp `2/54` lượt ở Part A.

### 3.2. Kiểm chứng chống Overfitting ở Part B (Đối chiếu `exp_16` vs `exp_17`)

- Trên **8 persona hoàn toàn mới** (từ WebAssembly/Rust, JLPT N2, IFRS, Tim mạch Y khoa, Kinh tế vĩ mô, Kafka, DELF B2 đến Power BI), hiệu ứng cá nhân hóa **giữ vững và thậm chí đồng đều hơn** so với bộ cũ ở `exp_16`:
  - `j:overall`: **`+0.625*`** `[+0.344, +1.000]` (**8/8 persona đều tăng**) so với `exp_16`: `+0.562*` (7/8).
  - `j:preference_fit`: **`+0.906*`** `[+0.531, +1.312]` (**8/8 persona đều tăng**) so với `exp_16`: `+0.938*` (6/8).
  - `j:weakness_targeting`: **`+0.469*`** `[+0.125, +0.812]` (Turn 2 đạt **`+0.812*`**) so với `exp_16`: `+0.469*`.
- **Ràng buộc thực tế ở `U2_jlpt_n2_commuter` (`opt = 25 phút`):** Cả hai điều kiện đều chỉ đạt `j:time_fit` thấp (1–2/5) vì Tier-1 hiện khóa cứng `estimated_minutes >= 30`, khiến người học chỉ có các phiên 25 phút không nhận được task <30 phút. Đây là đánh đổi thiết kế sản phẩm đáng lưu ý nếu mở rộng hỗ trợ micro-session trong tương lai.

### 3.3. Quan sát vận hành ngoài Linter (Timeout & Partial Schedule)

- **Timeout (`4/108 = 3.7%`):** Cả 4 lượt timeout (`U03 r3 ON`, `U04 r3 OFF`, `U08 r3 ON`, `U07 r3 ON`) đều xảy ra ở `milestone #6` hoặc `#7` khi Milestone Planner sinh lộ trình 6–7 chặng dưới trần thời gian `55s` của pipeline.
- **Yêu cầu xác nhận lịch một phần (`8/104 = 7.7%` lượt delivered, tập trung ở `U13_JLPT_N2_CRAM_B` với `5/6` lượt):** Bộ lập lịch tất định phát hiện chính xác quỹ giờ `MODE_B` chặt không đủ chứa hết toàn bộ task trước deadline và chặn an toàn bằng `PartialScheduleConfirmationRequiredError` (giữ **`0/104 = 0.00%`** lỗi ràng buộc cứng).

---

## 4. Theo dõi Ngân sách & Tính Toàn vẹn

- **Part A (E2E 18×3×2):** `2,785,794` prompt tokens, `1,197,896` output+thinking tokens → **`$3.8305`**.
- **Part A (Blind Judge):** `534,427` prompt tokens, `40,913` output+thinking tokens → **`$0.2626`**.
- **Part B (Gen + Blind Judge):** Gen `124,361`/`266,912`, Judge `53,138`/`11,699` → **`$0.7498`**.
- **Tổng chi phí thực tế toàn bộ `exp_17`:** **`$4.8429`** (trần cứng `$10.00`, ngưỡng dừng an toàn `$9.50`).
- **Lỗi ghi nhận ở Part B:** `0`.
