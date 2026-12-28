# Kiểm thử FocusFlow

Bộ bàn giao ngày **13/12/2026**, cập nhật truy vết use case ngày **14/12/2026**, xuất lại file Excel ngày **26/12/2026**. Bộ testcase truy vết theo 47 use case tại ngày 14/12/2026; [danh mục use case](../uml/03-specification/00-use-case-catalog.md) hiện có 51, nên 4 use case bổ sung sau chưa có trong ma trận. Mã use case theo dạng `UC-ACC/PLAN/EXEC/ADAPT/ADM`; mã `UC-01..28` trong `docs/srs/srs.md` (nội dung v1.4) chỉ dùng để đối chiếu. AGENTS.md và hai skill FocusFlow vẫn ghi 28 UC nên cần được cập nhật riêng; bộ QA chọn danh mục 47 UC vì đây là đặc tả use case chi tiết mới hơn, có ánh xạ 28→47 tại mục 3.0.

- [Excel testcase](../../docs_ute/07_minh_chung/FocusFlow-Testcases.xlsx): 316 ca, gồm 219 ca blackbox chức năng, 27 ca NFR/UAT/đánh giá và 70 whitebox input vectors; truy vết 47 use case và 83 yêu cầu/quy tắc/chỉ số. Mỗi ca một trang theo template; `TC_001`–`TC_246` trùng số thứ tự trong Phụ lục A của TC2.5. Người chạy gán theo phân công ở Bảng 1.11 và Bảng 6.3 của báo cáo, thành viên còn lại review.
- [CFG và phân tích D/U](whitebox-analysis.md): 19 hàm, 54 structural paths, dữ liệu/expected/actual và trace tương ứng.
- [Nguồn testcase](catalog/blackbox-cases.psv), [nguồn NFR/UAT](catalog/nonfunctional-cases.psv), [defects](catalog/defects.json), [manifest dọn test](catalog/cleanup-manifest.json).
- [Catalogue có thể đọc bằng máy](catalog/test-catalog.json): inventory automated từ source và kết quả JUnit đã ghép đúng module/class/test. Không coi inventory là số ca thực thi mới.

## Cách đọc kết quả

| Nhóm | Pass | Fail | Not Executed | Tổng |
|---|---|---|---|---|
| Blackbox chức năng | 193 | 11 | 15 | 219 |
| NFR/UAT/đánh giá | 21 | 2 | 4 | 27 |
| Whitebox | 70 | 0 | 0 | 70 |
| **Tổng** | **284** | **13** | **19** | **316** |

Kết quả là kết quả tại ngày ghi trong từng ca (14, 19 hoặc 24/12/2026); danh mục chưa được chạy lại toàn bộ sau đó. Một số ca `Fail` đã được sửa về sau, trạng thái hiện tại xem TC2.5. Các ca What-if, Micro-stepping và Reset Ritual vẫn ghi `Not Executed` vì tính năng chưa có trong bản được kiểm thử ngày 14/12.

Trong các ca `Pass`, 109 ca được xác nhận gián tiếp qua lần chạy chung của bộ unit/integration, nên ô kết quả thực tế chỉ ghi kết quả của cả bộ, không có số liệu riêng cho ca. Kết quả từng automated test nằm trong `test-catalog.json`.

Whitebox 70 vectors chạy trên aggregate mới, thời gian cố định, không DB/Redis/LLM. Chúng phủ 54 đường của 19 CFG **ở mức statement**. AND/OR, conditional expressions và callee không mở rộng thành graph riêng. Không kết luận mọi condition/all-DU-path của toàn bộ dự án đã phủ. JSON trace được ràng buộc bằng hash source/helper/graph; evidence cũ không được coi là VERIFIED.

Gate coverage hiện dùng tỷ lệ gộp statement và branch. XML cho phép xem branch riêng; scheduling engine chưa đạt tiêu chí 95% branch. Xem `QA-GATE-01`. Dữ liệu thực nghiệm khả dụng và SUS được lưu tại `docs/testing/uat-sus-report/`: [Vòng 1](../../docs_ute/07_minh_chung/tai_lieu_pdf/summary-vong-1-do-lai.pdf) (`n = 10`, `TSR 96.0%`, `SUS 88.0`, `KPI-1` `2.57 phút`, `KPI-2` `90.9%`, `KPI-3` `98.2%`) và [Vòng 2](../../docs_ute/07_minh_chung/tai_lieu_pdf/summary-vong-2.pdf) (`n = 10`, `TSR 100%`, `SUS 88.25`, `KPI-1` `1.93 phút`, `KPI-2` `100%`, `KPI-3` `100%`); riêng các chỉ số vận hành sản xuất chưa có telemetry dài hạn như uptime thực tế (`NFR-AVAIL-001`), P95 latency LLM trả phí (`EVAL-07`) và chi phí token sản xuất (`EVAL-08`) vẫn không được suy diễn từ stub.

## Cấu trúc bộ test

```text
backend/tests/
  unit/<context>/       logic domain/use case/stub; không tự đọc .env thật
  integration/<context>/ API, PostgreSQL, Redis và composition root cần DB
  ai_evals/             golden/property evaluation offline
  helpers/              stubs, input vectors; không nằm trong backend/src
  e2e_stub/             HTTP LLM stub riêng
frontend/
  src/**/*.spec.ts      unit/component cạnh mã nguồn
  e2e/*.spec.ts         tên theo nghiệp vụ
  e2e/helpers/          đăng ký OTP và fixture availability dùng chung
scripts/testing/        tái tạo catalogue, trace và bản xuất
artifacts/quality/     JUnit, coverage, log, ảnh; không phải nguồn testcase
```

Đã chuyển/tách các ca API/DB khỏi vị trí rải rác, gom 4 bản sao helper và xóa package rỗng. **Không xóa testcase chỉ vì giống tên**. Manifest ghi lý do và vị trí thay thế. E2E billing `p2b2b-functional-integration.spec.ts` đang có thay đổi của người dùng nên giữ nguyên tên/vị trí. Báo cáo lịch sử không bị sửa để phù hợp kết quả mới; dùng manifest để tra đường dẫn cũ.

## Chạy lại

Từ repo root, cần Docker và dependencies backend/frontend đã cài:

```bash
bash scripts/testing/run_backend_isolated.sh
```

Runner dùng container QA và credential giả; PostgreSQL cổng 55432, Redis cổng 56379, Mailpit SMTP 51025/UI 58025. Integration dùng DB `focusflow_integration_test` và Redis DB1, **tách** khỏi E2E DB `focusflow_test`/Redis DB0. Việc tách này tránh scheduler của E2E xử lý outbox/overdue của integration. Root pytest bootstrap tắt default dotenv trước collection; `Settings(_env_file=...)` tường minh vẫn được hỗ trợ. Không chạy integration lên dữ liệu thật.

Frontend dùng các gate hiện có:

```bash
bash scripts/quality-gates.sh frontend-static
PLAYWRIGHT_BASE_URL=http://127.0.0.1:54200 \
BACKEND_API_URL=http://127.0.0.1:58000/api/v1 \
MAILPIT_API_URL=http://127.0.0.1:58025/api/v1 \
pnpm --dir frontend exec playwright test --reporter=list,junit
```

E2E cần frontend ở 54200 proxy `/api` sang 58000, API + Taskiq worker + scheduler, Mailpit và HTTP LLM stub. Dùng cấu hình E2E trong `docker-compose.e2e.yml`: `LLM_BASE_URL` trỏ stub, `AI_CONFIG_SOURCE=env`, `BILLING_RELEASE_MODE=FREE_BETA`, calendar encryption key giả hợp lệ. Worker cần cho email/AI job; scheduler cần cho outbox/notification. Chưa cấu hình đủ hạ tầng thì ghi BLOCKED, không gán product defect. Nếu Node Homebrew lỗi `llhttp`, thêm thư mục Node bundled vào `PATH`; không sửa dependency/CI để bỏ gate.

## Tái tạo tài liệu

Xuất lại file Excel từ `test-catalog.json` (cần `openpyxl` và file template `Final testing project.xlsx`, không lưu trong repo):

```bash
python3 scripts/testing/build_testcase_workbook.py --template "<đường dẫn template>" --output docs_ute/07_minh_chung/FocusFlow-Testcases.xlsx
```

Không sửa trực tiếp file Excel: cập nhật nguồn trước để lần xuất sau không mất thay đổi.

Các script cũ hiện chưa chạy lại được: `build_catalog.py` đọc `docs/uml/use-case-specifications.md` (đã bị thay bằng thư mục `docs/uml/03-specification/`); `build_workbook.mjs` và `build_summary.py` cần log trong `artifacts/quality/test-audit/`, thư mục này không còn. Bản Word tóm tắt do `build_summary.py` sinh ra cũng không còn.

## Những mục còn mở

- `QA-GATE-01`: branch coverage của scheduling engine chưa đạt 95%; gate hiện chỉ chặn coverage gộp.
- `ENV-QA-001`: môi trường QA thiếu cấu hình webhook thanh toán.
- `SPEC-01..03`: lệch tên/phiên bản SRS, auth trực tiếp/reset link so với OTP, và reference mock/schema cũ. Chưa sửa SRS/ADR hoặc code sản phẩm.

`DEF-QA-001` đến `DEF-QA-008` đã sửa hoặc đóng theo TC2.5 (mục defect); `catalog/defects.json` vẫn ghi `OPEN` và cần cập nhật riêng.
