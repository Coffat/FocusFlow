# Báo cáo Kiểm chứng Thực nghiệm Sau Refactor (Post-Refactor Live LLM Validation — Exp 16)

- **Ngày thực hiện:** 2026-11-27T17:26:42Z
- **Model sinh:** `gemini-3.8-flash-medium` | **Blind Judge:** `gemini-3.8-flash-low`
- **Nguyên tắc đo kiểm:** Chạy trực tiếp trên mã nguồn sản phẩm sau refactor (**0 monkeypatch logic sản phẩm**, **0 chỉnh sửa `backend/src/` hay `backend/tests/`**).
- **Đơn giá quy đổi (đồng nhất `exp_15`):** `$0.30 / 1M prompt tokens`, `$2.50 / 1M output+thinking tokens`.
- **Tổng chi phí thực tế:** **`$1.1960` / `$1.50`** (Part A: `$0.4499`, Part B: `$0.7461`).
- **Mã nguồn & dữ liệu:** [exp_16_post_refactor_validation.py](file:///Users/vuthang/Documents/FocusFlow/scripts/experiments/exp_16_post_refactor_validation.py), [post_refactor_validation.json](file:///Users/vuthang/Documents/FocusFlow/docs/experiments/post_refactor_validation.json)

---

## 0. Kết luận điều hành (Executive Summary)

1. **Part A — E2E Gate Benchmark (`HARD_6_GOALS` × 2 reps = 12 lượt E2E thật):**
   - **0 LLM Gate calls (`0`)** được gọi trên cấu hình mặc định sau refactor (Dual Critics & Arbiter đã gỡ sạch, `enable_tier3_judge=False` → `judge_status = {'SKIPPED': 11}`).
   - **Giảm mạnh chi phí & độ trễ so với `HARD_6` `ON` trước refactor:** Calls `12.11` → **`6.92`** (`-42.9%`), Prompt tokens `73,549` → **`28,922`** (`-60.7%`), Latency `65.9s` → **`54.6s`** (`-17.2%`), Chi phí `$0.0515` → **`$0.0375/lượt`** (`-27.2%`).
   - **An toàn ràng buộc cứng giữ tuyệt đối:** Tỉ lệ delivered **11/12 (91.7%)**, **0/11 (0.00%) lỗi ràng buộc cứng lọt ra ngoài** (bao gồm kiểm tra độc lập cả `DUPLICATE_REQUIRED_CONCEPT = 0` và `PREREQUISITE_ORDER_INVERSION = 0`).
2. **Part B — Personalization Live A/B (`8 persona × 2 điều kiện × 2 reps × 2 turns` = 64/64 lượt hợp lệ + Blind Judge):**
   - Toàn bộ chuỗi sản phẩm mới (`extract_explicit_memories_from_clarification` → `LearnerProfileQueryAdapter` → `RoadmapContextBuilder.assemble_harness_context` → `TASK_DECOMPOSER_SKILL` v2.0.0) hoạt động thông suốt với **0 monkeypatch**.
   - **Bước nhảy chất lượng cá nhân hóa (`SHIPPED_AFTER_REFACTOR − E_PROFILE_ONLY`):** `overall` **`+0.562*`** `[+0.281, +0.875]` (7/8) (so với trước refactor `−0.062`), `preference_fit` **`+0.938*`** `[+0.375, +1.531]` (6/8) (so với trước refactor `0.000`), `weakness_targeting` **`+0.469*`** `[+0.312, +0.594]` (7/8) (so với trước refactor `−0.208*`).

---

## 1. Part A — Post-Refactor E2E Gate Benchmark (`HARD_6_GOALS` × 2 reps)

### 1.1. Bảng đối chiếu Trước vs Sau Refactor (`HARD_6_GOALS`)

| Chỉ số (trung bình/lượt trên `HARD_6_GOALS`) | Trước refactor (`ON` — 18 lượt) | Trước refactor (`LLM_OFF` — 18 lượt) | **Sau refactor (Production Default — 12 lượt)** | Chênh lệch Sau vs `ON` |
|---|---:|---:|---:|---:|
| **Delivered (giao được lịch)** | 18/18 (100.0%) | 16/18 (88.9%) | **11/12 (91.7%)** | `-8.3%` |
| **Lọt lỗi ràng buộc cứng (Tier 1/2, Coverage, MS + Prereq)** | **0/18 (0.00%)** | **0/16 (0.00%)** | **0/11 (0.00%)** | **`0.00%`** |
| **Số lần gọi LLM / lượt** | 12.11 | 7.28 | **6.92** | **`-5.19` (`-42.9%`)** |
| **Số lần gọi LLM Gate (`CRITIC`/`ARBITER`/`TIER3`)** | ~5.00 | 0.00 | **0.00** (`0` tổng) | **`−100.0%`** |
| **Prompt tokens / lượt** | 73,549 | 25,316 | **28,922** | **`-44,627` (`-60.7%`)** |
| **Output+Thinking tokens / lượt** | 11,785 | 10,990 | **11,526** | **`-259` (`-2.2%`)** |
| **Độ trễ tường (wall-clock) / lượt** | 65.9s | 54.1s | **54.6s** | **`-11.3s` (`-17.2%`)** |
| **Chi phí ước tính (USD) / lượt** | $0.0515 | $0.0351 | **$0.0375** | **`-0.0140` (`-27.2%`)** |

- **Phân bổ call theo loại (Sau refactor):** `{'DECOMPOSER': 5.333, 'MS_PLANNER': 1.583}`.
- **Số lượt kích hoạt retry tất định (Milestone / Local):** `7/12` (trong đó `7/12` lượt kích hoạt self-correction retry ở `MS_PLANNER` nhờ cổng tất định mới `DUPLICATE_REQUIRED_CONCEPT` / `PREREQUISITE_ORDER_INVERSION` — vốn trước refactor Dual Critics chặn `0/18`, và ngay cả khi cộng chi phí retry này tổng chi phí & độ trễ vẫn giảm mạnh).
- **Lệch thứ tự ngày milestone:** `0/11`.

### 1.2. Chi tiết từng lượt chạy Part A

| Scenario | Rep | Delivered | Passed | Calls | Prompt tok | Out+Think tok | Wall (s) | Cost (USD) | Judge | Hard Viols | Retries |
|---|---:|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| `H_E2E_01_DISTRIBUTED_GO` | 1 | YES | YES | 5 | 20,460 | 8,579 | 33.5 | $0.0276 | `SKIPPED` | 0 | 0 |
| `H_E2E_03_K8S_SECURITY_TERRAFORM` | 1 | YES | YES | 6 | 26,592 | 10,775 | 49.1 | $0.0349 | `SKIPPED` | 0 | 1 |
| `H_E2E_02_EMBEDDED_RUST_RTOS` | 1 | NO | TIMEOUT | 9 | 36,176 | 15,089 | 95.4 | $0.0486 | `None` | None | 1 |
| `H_E2E_04_LAKEHOUSE_SPARK_ICEBERG` | 1 | YES | YES | 8 | 35,271 | 13,845 | 54.9 | $0.0452 | `SKIPPED` | 0 | 0 |
| `H_E2E_05_FULLSTACK_NEXTJS_PG` | 1 | YES | YES | 7 | 25,830 | 10,113 | 52.0 | $0.0330 | `SKIPPED` | 0 | 1 |
| `H_E2E_01_DISTRIBUTED_GO` | 2 | YES | YES | 5 | 20,688 | 8,376 | 34.0 | $0.0272 | `SKIPPED` | 0 | 0 |
| `H_E2E_06_MLOPS_LLMOPS_PROD` | 1 | YES | YES | 7 | 30,407 | 11,932 | 49.9 | $0.0389 | `SKIPPED` | 0 | 0 |
| `H_E2E_03_K8S_SECURITY_TERRAFORM` | 2 | YES | YES | 6 | 26,355 | 10,658 | 49.2 | $0.0345 | `SKIPPED` | 0 | 1 |
| `H_E2E_02_EMBEDDED_RUST_RTOS` | 2 | YES | YES | 8 | 35,848 | 13,575 | 69.6 | $0.0447 | `SKIPPED` | 0 | 1 |
| `H_E2E_04_LAKEHOUSE_SPARK_ICEBERG` | 2 | YES | YES | 9 | 33,467 | 13,320 | 56.6 | $0.0433 | `SKIPPED` | 0 | 0 |
| `H_E2E_05_FULLSTACK_NEXTJS_PG` | 2 | YES | YES | 6 | 25,681 | 11,118 | 50.6 | $0.0355 | `SKIPPED` | 0 | 1 |
| `H_E2E_06_MLOPS_LLMOPS_PROD` | 2 | YES | YES | 7 | 30,288 | 10,934 | 60.4 | $0.0364 | `SKIPPED` | 0 | 1 |

---

## 2. Part B — Post-Refactor Personalization Live A/B (64 runs + Blind Judge)

### 2.1. Điểm trung bình theo điều kiện (Sau refactor, N = 32 vs 32 lượt hợp lệ)

| Điều kiện | `j:overall` (1–5) | `j:preference_fit` (1–5) | `j:weakness_targeting` (1–5) | `j:time_fit` (1–5) | `d:pref_type_share` | `d:weak_task_share` | `d:mean_abs_dev_opt` (phút) | `d:outcome_coverage` | `d:minutes_in_range` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`E_PROFILE_ONLY`** | 3.438 | 3.250 | 3.500 | 4.750 | 0.471 | 0.521 | 1.54 | 1.000 | 1.000 |
| **`SHIPPED_AFTER_REFACTOR`** | **4.000** | **4.188** | **3.969** | **4.688** | **0.483** | **0.608** | **2.75** | **1.000** | **1.000** |

### 2.2. So sánh ghép cặp Trước vs Sau Refactor (Paired Cluster-Bootstrap 95% CI, cluster = 8 persona)

Dấu `*` chỉ khoảng tin cậy 95% không chứa 0 (có ý nghĩa thống kê):

| Chỉ số | Trước refactor (`B_SHIPPED − E_PROFILE_ONLY`, exp 15) | **Sau refactor (`SHIPPED_AFTER_REFACTOR − E_PROFILE_ONLY`, exp 16)** | Tham chiếu trần tiềm năng (`D_UPPER − E_PROFILE_ONLY`, exp 15) |
|---|---|---|---|
| **`j:overall`** | `-0.062` `[-0.208, +0.083]` (3/8) | **`+0.562*`** `[+0.281, +0.875]` (7/8) | `+0.438*` `[+0.229, +0.688]` (7/8) |
| **`j:preference_fit`** | `+0.000` `[-0.208, +0.229]` (2/8) | **`+0.938*`** `[+0.375, +1.531]` (6/8) | `+0.792*` `[+0.417, +1.167]` (7/8) |
| **`j:weakness_targeting`** | `-0.208*` `[-0.375, -0.063]` (0/8) | **`+0.469*`** `[+0.312, +0.594]` (7/8) | `+0.104*` `[+0.021, +0.188]` (4/8) |
| **`j:time_fit`** | `-0.083` `[-0.333, +0.104]` (1/8) | **`-0.062`** `[-0.250, +0.125]` (1/8) | `+0.188` `[-0.042, +0.542]` (2/8) |
| **`d:pref_type_share`** | `-0.023` `[-0.063, +0.025]` (2/8) | **`+0.013`** `[-0.037, +0.063]` (4/8) | `+0.030` `[-0.031, +0.073]` (7/8) |

### 2.3. Phân tách Turn 1 vs Turn 2 (`SHIPPED_AFTER_REFACTOR − E_PROFILE_ONLY`)

| Chỉ số | Turn 1 (Clarification + Prove Mode nền + Weekly Review) | Turn 2 (+ Prove Mode yếu sau Turn 1) |
|---|---|---|
| `j:overall` | **`+0.562*`** `[+0.250, +0.875]` (6/8) | **`+0.562*`** `[+0.125, +1.062]` (4/8) |
| `j:preference_fit` | **`+0.938*`** `[+0.312, +1.562]` (5/8) | **`+0.938*`** `[+0.312, +1.625]` (5/8) |
| `j:weakness_targeting` | **`+0.438*`** `[+0.125, +0.750]` (4/8) | **`+0.500*`** `[+0.125, +0.875]` (4/8) |
| `j:time_fit` | **`-0.125`** `[-0.312, +0.000]` (0/8) | **`+0.000`** `[-0.375, +0.375]` (1/8) |

---

## 3. Theo dõi Ngân sách & Tính toàn vẹn

- **Part A:** `347,063` prompt tokens, `138,314` output+thinking tokens → **`$0.4499`**.
- **Part B (Gen):** `109,696` prompt tokens, `265,852` output+thinking tokens.
- **Part B (Blind Judge):** `46,623` prompt tokens, `13,833` output+thinking tokens.
- **Part B Tổng:** **`$0.7461`**.
- **Tổng toàn thí nghiệm `exp_16`:** **`$1.1960`** (trần ngân sách `$1.50`).
- **Lỗi ghi nhận ở Part B:** `0`.
