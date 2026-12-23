# Báo cáo kiểm thử FocusFlow — đợt 11/12/2026

Bản tóm tắt có kiểm soát phiên bản cho Chương 6 và Phụ lục F của `docs_ute/04_bao_cao/BaoCao-FocusFlow.docx`.
Số liệu thô nằm trong `docs/testing/evidence/` (k6) và `artifacts/` (JUnit, coverage; không commit).

## 1. Tổng hợp theo tầng

| Tầng | Số ca | Kết quả | Ghi chú |
|---|---:|---|---|
| Đơn vị backend (hộp trắng) | 1.009 | 1.009/1.009 | pytest, gồm property-based (Hypothesis, seed cố định) |
| Đơn vị frontend | 964 | 964/964 | Vitest, 131 tệp |
| Tích hợp backend | 167 | 166/167 | ca trigger chờ áp migration 0024 lên DB kiểm thử (DB dev đã áp, trigger có) |
| AI eval ngoại tuyến | 281 | 281/281 | golden 223/223, workflows v2 120/120 |
| Hộp đen API | 43 | 43/43 | BB-SEC-14 đạt sau khi sửa DEF-T02 |
| E2E Playwright (7 bộ CI) | 31 | 31/31 | stack Docker + LLM HTTP stub |
| Hiệu năng k6 | 4 kịch bản | Đạt M2.11 | xem mục 3 |

Số 31/31 là kết quả của [GitHub Actions run 51324856952](https://github.com/Coffat/FocusFlow/actions/runs/51324856952): log job `e2e` ghi 31 ca đạt trong 7 tệp. Một lệnh CI cũ tham chiếu 3 tên tệp trước khi đổi tên; Playwright chỉ chọn 19 ca trong 4 tệp và vẫn trả mã thành công. CI hiện kiểm tra sự tồn tại của cả 7 tệp và xác nhận Playwright chọn đủ 31 ca trước khi chạy, để không nhầm 19 ca được chọn với 31 ca của bộ kiểm thử.

Bao phủ backend (toàn bộ test): câu lệnh 88,6%, nhánh 74,7% trên 37.492 dòng / 10.850 nhánh.
Cổng CI (`scripts/quality-gates.sh backend-tests`, 3 module lõi): 95,45% ≥ 95%.
Static gate: ruff, ruff format, `mypy --strict`, import-linter (5 kept, 0 broken) đều sạch.

## 2. Bộ kiểm thử mới trong đợt này

- `frontend/e2e/blackbox-api.spec.ts`: 43 ca hộp đen (EP, BVA, bảng quyết định, chuyển trạng thái, IDOR/RBAC/CSRF). Chưa đưa vào job `e2e` của CI.
- `backend/tests/unit/account/domain/test_daily_ceiling_basis_path.py`: kiểm thử đường cơ sở (V(G) = 4) cho `validate_daily_ceiling`.
- `scripts/perf/k6/`: kịch bản k6 (`focusflow-load.js`, `lib.js`) và `summarize.py` (tóm tắt CSV theo endpoint và theo số VU).

## 3. Hiệu năng (k6)

Mười endpoint đọc thường nhật, 20 tài khoản tạo qua OTP thật, think time 1–2 s.

| Hồ sơ | VU | Request | p50 | p95 | p99 | Lỗi |
|---|---:|---:|---:|---:|---:|---:|
| Load (API, cổng 18000) | 20 | 25.780 | 5,2 ms | **16,9 ms** | 25,4 ms | 0 |
| Load (qua dev-server proxy) | 20 | 25.160 | 7,3 ms | 22,5 ms | 46,9 ms | 1 (ECONNRESET tại proxy) |
| Stress | 100 | 59.850 | 63,0 ms | 361,4 ms | 519,1 ms | 0 |
| Spike | 80 | 13.410 | 91,2 ms | 198,0 ms | 261,1 ms | 0 |

p95 vượt 200 ms từ khoảng 60–70 VU. Backend chạy một tiến trình Uvicorn (cả dev và prod); chưa đo CPU riêng.
Giới hạn: đo trên một máy dev (Docker Desktop), dữ liệu mỗi tài khoản còn nhỏ.

Chạy lại:

```bash
k6 run -e PROFILE=load -e BASE_URL=http://127.0.0.1:18000 -e ORIGIN=http://127.0.0.1:3000 \
  --summary-export=artifacts/perf/load-summary.json --out csv=artifacts/perf/load.csv \
  scripts/perf/k6/focusflow-load.js
python3 scripts/perf/k6/summarize.py artifacts/perf/load.csv --json artifacts/perf/load-endpoints.json
```

Stack: `BACKEND_PORT=18000 docker compose -f docker-compose.yml -f docker-compose.e2e.yml up -d --build`
(cần `CALENDAR_ENCRYPTION_KEY`; Mailpit ở cổng 8025 để đọc OTP). Rate limit đăng ký OTP là 60 lần/5 phút/IP:
chạy k6, bộ hộp đen và E2E liền nhau từ cùng một IP có thể gặp 429.

## 4. Defect phát hiện trong đợt

| Mã | Mô tả | Mức | Trạng thái |
|---|---|---|---|
| DEF-T01 | `ai_provider_configs` có `updated_at` nhưng thiếu trigger `fn_set_updated_at` | Low | Đã sửa — migration `0024_ai_provider_cfg_trigger`, `schema.sql` sinh lại |
| DEF-T02 | `LoginResponseSchema` trả `access_token` trong body, lệch tiêu chí UC-02 “100% token trong HttpOnly Cookie” | Medium | Đã sửa — bỏ `access_token`/`token_type` khỏi body (breaking cho client đọc token từ body), tái sinh `schema.d.ts` |
| DEF-T03 | Test tích hợp khẳng định cứng 36 bảng/26 trigger; đếm bảng phụ thuộc thứ tự import | Low | Đã sửa |
| DEF-T04 | 4 ca E2E ngoài CI (`e2e_full_workflow`, `p2b2a`) lệch UI hiện tại (`/403`, selector Prove, dialog WebCal) | Low | Mở — nợ test |
| DEF-T05 | Lập kế hoạch AI p95 70,1 s (EXP-19) vượt NFR-PERF-001 | High | Còn mở. EXP-20 ngày 23/12 đo p95 38,3 giây trên 27/36 lượt hoàn tất, chưa đạt 35 giây. 9 lượt lỗi do gateway hết hạn mức. |
| DEF-T06 | Phiên tối ưu 20–25 phút xung đột `AI_BLOCK_MIN_MINUTES = 30` → PlanInfeasible bất định | Medium | Đã sửa phân rã và giới hạn ngày liên tiếp. D08 và D13 tạo được lịch một phần, khối AI vẫn tối thiểu 30 phút theo SRS. |

Chi tiết [kiểm tra sau sửa ngày 23/12](uat-sus-report/findings.md) và [kết quả từng lượt](uat-sus-report/retest-ai.csv). Dữ liệu EXP-19 ban đầu được giữ nguyên.

Môi trường: lần chạy dùng Node 24 (`/usr/local/bin/node`) vì Node 26 của Homebrew trên máy thiếu `libllhttp.9.4.dylib`.
