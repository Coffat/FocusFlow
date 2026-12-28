# UAT/SUS vòng 1 — kiểm tra sau sửa ngày 23/12/2026

**Đã xử lý 12/13 phát hiện trong phạm vi kiểm tra local.** M-07 còn mở chờ đo trên staging: p95 lập kế hoạch tại EXP-20 giảm còn 38,3 giây (đạt ngưỡng EVAL-07 hiện hành ≤ 60 giây). Phần Monthly Review của M-07 đã qua 6/6 lượt thử.

**Cập nhật ngày 25/12:** [EXP-19 đo lại](../../../docs_ute/07_minh_chung/tai_lieu_pdf/exp_19_five_layer_eval_rerun_2026-12-25.pdf) có p95 54,8 giây với tối đa 6 cột mốc (đạt ngưỡng EVAL-07 hiện hành ≤ 60 giây; lần đo ngày 24/12 đạt 28,9 giây), chi phí 0,212 USD/lộ trình và 0,041 USD/cột mốc (đều đạt EVAL-08). Phần độ trễ của M-07 vẫn mở chờ đo trên bản triển khai đích vì có 1 lượt vượt trần 60 giây của NFR-PERF-001 lúc gateway chậm (D10 lượt 1: 61,5 giây). 34/35 Monthly Review dùng LLM.

Bản kiểm tra là working tree dựa trên `6cd7fe4`. Mã `M` chỉ lỗi Major, `m` chỉ lỗi Minor. “Đã sửa” nghĩa là hành vi được kiểm tra trên bản local theo phạm vi ghi bên dưới. Chưa triển khai bản này lên staging và chưa đo lại SUS hay TSR với người tham gia mới.

Dữ liệu gốc nằm trong [kết quả tác vụ](results-metrics.csv) và [báo cáo vòng 1](summary.md). Số liệu ngày 16–19/12 thuộc bản staging cũ. Kết quả mới gồm kiểm tra trình duyệt, API và [thí nghiệm AI](retest-ai.csv) với dữ liệu giả lập. Xem thêm [sổ lỗi](../../../docs_ute/07_minh_chung/tai_lieu_pdf/defect-log.pdf), [báo cáo kiểm thử tháng 12](../../../docs_ute/07_minh_chung/tai_lieu_pdf/test-report-2026-12.pdf) và [EXP-19 gốc](../../../docs_ute/07_minh_chung/tai_lieu_pdf/exp_19_five_layer_eval_report.pdf).

## 1. Các phát hiện Major

| Mã | Vấn đề ghi nhận | Kết quả sau sửa |
|---|---|---|
| **M-01** | P04 nhận liên kết lập trình khi ôn JLPT N3. Trước sửa, 6/6 liên kết cho mục tiêu kế toán là tài liệu IT. | **Đã sửa.** [Bộ lọc học liệu](../../../backend/src/planning/application/services/learning_resource_discovery.py) phân biệt miền kiến thức. [Test hồi quy](../../../backend/tests/unit/planning/test_m01_non_it_resource_filtering.py) có JLPT, kế toán và mục tiêu chưa có trong danh mục. Kết quả 40/40 link đúng miền kế toán thuộc lần kiểm tra staging 19/12. |
| **M-02** | EXP-19 ghi nhận 279/279 nhiệm vụ với mục tiêu tiếng Anh bị chuyển sang tiếng Việt. | **Đã sửa cơ chế ép tiếng Việt.** [Quy tắc ngôn ngữ](../../../backend/src/shared_kernel/application/harness/output_language.py) dùng tiêu đề và mô tả để chọn `en`, `vi` hoặc yêu cầu theo ngôn ngữ mục tiêu khi chưa rõ. Áp dụng cho làm rõ, hỏi tiếp, tạo cột mốc, nhiệm vụ và Prove Mode. Kịch bản Rust tiếng Anh ở mức LOW có 8 cột mốc, 35 tiêu đề nhiệm vụ và câu hỏi Prove bằng tiếng Anh. Chưa chạy lại toàn bộ 279 nhiệm vụ hay hội thoại làm rõ trên staging. |
| **M-03** | P03, P07, P10 gặp tràn ngang ở 768px. P10 không kịp áp dụng lịch học bù. | **Đã sửa.** Đo lại `scrollWidth = 753px` ở viewport 768px trên bốn trang của DEF-QA-008. Playwright kiểm tra thêm [hộp thoại học bù](../../../frontend/e2e/overdue-recovery.spec.ts) và [lịch học](../../../frontend/e2e/schedule-layout.spec.ts). |
| **M-04** | P02 và P09 phải tìm giờ rảnh trong menu tài khoản khi làm T1. | **Đã sửa.** [Thanh điều hướng](../../../frontend/src/app/layout/main-layout/app-navbar/app-navbar.component.ts) có Thời gian rảnh trên desktop và mobile. [Dashboard chưa có lộ trình](../../../frontend/src/app/features/dashboard/ui/dashboard-empty-state.component.ts) có liên kết trực tiếp. Đã mở từ menu tới `/availability` ở 375, 768, 1024 và 1280px. |
| **M-05** | P09 hết 6 phút ở T5 vì không tìm thấy Tạm dừng trên trang chi tiết. P02 cũng khó tìm thao tác điều chỉnh lịch. | **Đã sửa.** [Trang chi tiết](../../../frontend/src/app/features/roadmaps/components/roadmap-page/roadmap-page.component.html) mở Tạm dừng khi `ACTIVE` và Tiếp tục khi `PAUSED`. [Playwright](../../../frontend/e2e/roadmap-detail.spec.ts) mở đúng hai hộp thoại ở 375px. Kiểm tra này dùng dữ liệu dựng sẵn, chưa xác nhận lại đồng bộ lịch ngoài. |
| **M-06** | UI bỏ trống giá trị 25 phút. Người học phiên 20–25 phút nhận nhiệm vụ dài hoặc lịch 13 ngày liên tiếp. | **Đã sửa giới hạn và giao diện.** Xem mục 3 về thời lượng, giới hạn ngày và kết quả D08, D13. |
| **M-07** | EXP-19 đo p95 lập kế hoạch 70,09 giây. Tỷ lệ Monthly Review chuyển sang nội dung dự phòng là 38,5%. | **Đã sửa dữ liệu Monthly Review. Độ trễ đạt EVAL-07 (≤ 60 giây) cả ngày 24/12 và 25/12 trên local, còn mở chờ đo staging (1 lượt ngày 25/12 vượt trần 60 giây của NFR-PERF-001: D10 lượt 1 mất 61,5 giây).** [Monthly Review](../../../backend/src/evaluation/application/use_cases/periodic_review.py) đưa số liệu các tuần con theo thứ tự thời gian vào cả prompt và `allowed_numbers`, kể cả thống kê phân nhóm. Không chuyển ghi chú tự do. Xem mục 4 về độ trễ. |

## 2. Các phát hiện Minor

| Mã | Vấn đề ghi nhận | Kết quả sau sửa |
|---|---|---|
| **m-01** | P01, P05 và P10 khó nhận biết lịch nháp. | **Đã sửa.** Nhãn Bản nháp hiển thị khi xem lịch đề xuất. Test trang chi tiết xác nhận chưa có yêu cầu Apply trước khi người học xác nhận cảnh báo và bấm Áp dụng lịch. |
| **m-02** | P06 và P09 phản ánh thuật ngữ khó hiểu. P08 cần gợi ý khi dừng sớm. P10 cần hướng dẫn bắt đầu. | **Đã sửa các vị trí được nêu.** Đổi nhãn cả trên [trang lỗi](../../../frontend/src/app/features/errors/error-page.component.ts), giải thích quỹ giờ linh hoạt và khung giờ cố định, thêm hướng dẫn 3 bước ở Dashboard trống. [Hộp thoại dừng sớm](../../../frontend/src/app/features/workspace/ui/workspace-finalize-modal.component.ts) hiển thị ô ghi chú kèm gợi ý một câu. |
| **m-03** | Nút khóa dự phòng chỉ hiện thông báo tĩnh. | **Đã sửa giao diện.** [Màn hình OTP](../../../frontend/src/app/features/auth/otp-validation/otp-validation.component.html) chỉ cung cấp thao tác được hỗ trợ, gồm nhập mã và gửi lại OTP. Không có cơ chế đăng nhập bằng khóa dự phòng. |
| **m-04** | Năm ca biên API DEF-QA-003 đến 007. | **Bốn lỗi đã sửa, một kỳ vọng sai.** Kết quả HTTP ở mục 3. |
| **m-05** | Nhánh ngoài Gemini bỏ qua tools, thinking level, fallback và sửa JSON. | **Đã sửa và kiểm thử offline.** [LiteLLMAdapter](../../../backend/src/shared_kernel/infrastructure/external_ai/litellm_adapter.py) giới hạn tool theo khai báo, số lần và thời gian, truyền `reasoning_effort`, thử model dự phòng cùng provider khi lỗi tạm thời, sửa phản hồi sai schema tối đa một lần và cộng token. [Test adapter](../../../backend/tests/unit/shared_kernel/test_round_one_ai.py) dùng phản hồi mô phỏng. Chưa thử với provider ngoài Gemini thật. |
| **m-06** | Một số tên icon lọt vào nội dung trình đọc màn hình. | **Đã sửa.** [AppIconComponent](../../../frontend/src/app/shared/ui/app-icon/app-icon.component.ts) đặt `aria-hidden="true"` trên host. Các tên ligature được báo không còn là văn bản của nút. Chưa đánh giá lại toàn bộ WCAG. |

## 3. Kiểm tra API và lịch học

Kiểm tra FastAPI qua ASGI, thay dependency nhận diện người học bằng tài khoản kiểm thử. PostgreSQL 16 tạm chạy migration đến `0026_pdpl_compliance`. [Bộ test HTTP](../../../backend/tests/integration/test_blackbox_core_flows.py) có các ca kiểm tra sau sửa.

| Mã | Dữ liệu và kết quả |
|---|---|
| DEF-QA-003 | PATCH hồ sơ với ba dấu cách trả 422. Tên được cắt khoảng trắng hai đầu trước khi kiểm tra độ dài. |
| DEF-QA-004 | Mode A nhận 12,05 và 14 giờ, từ chối 14,01 giờ với 422. [OS-06](../../srs/srs.md#L2142) quy định 0,5–14 giờ/ngày. Trần 12 giờ trong test cũ là sai. |
| DEF-QA-005 | Đề xuất thủ công 10 phút trả 422 với vi phạm `MANUAL_TASK_DURATION_OUT_OF_BOUNDS`. 15 phút trả 201 và tạo `DRAFT`. |
| DEF-QA-006 | Sau khi lưu trữ, PATCH đổi tên trả 422. GET lại vẫn là `ARCHIVED` và giữ nguyên tên. Chặn cả sửa lộ trình `COMPLETED`. |
| DEF-QA-007 | Khi còn nhiệm vụ khác, Complete lần đầu trả 200, lần hai trả 409 `INVALID_TASK_STATE`. Giá trị `completed_at` không đổi. |
| DEF-QA-008 | Không thấy tràn ngang ở `/roadmaps`, `/workspace`, `/schedule`, `/analytics` tại 768px. Trình duyệt Chromium local dùng API mô phỏng. |

**Thời lượng và ngày nghỉ.** [Trang Thời gian rảnh](../../../frontend/src/app/features/settings/components/availability-config/availability-config.component.html) hỗ trợ 25 phút và giữ cả giá trị tùy chọn từ API. Ưu tiên SRS v1.3 về khối AI 30–120 phút và thủ công 15–240 phút. ADR-009 cần đồng bộ cận dưới. [Bộ phân rã](../../../backend/src/planning/application/services/milestone_scoped_decomposer.py) khuyến nghị 30–45 phút cho người học phiên ngắn, giữ tổng công sức và giới hạn số nhiệm vụ mỗi lần sinh. Đây là khuyến nghị về độ dài nhiệm vụ, không bảo đảm mọi nhiệm vụ đều kéo dài đúng 25 phút.

Khi bật tối ưu nhịp học mặc định, [engine](../../../backend/src/planning/domain/services/spatio_temporal_engine.py) kiểm tra số ngày liên tiếp từ lịch cơ sở để nhánh dự phòng cũng tuân thủ. Với 13 nhiệm vụ 60 phút trong 13 ngày, mỗi ngày chỉ rảnh 60 phút và giới hạn 5 ngày liên tiếp, engine giữ đủ 13 nhiệm vụ và báo phần chưa thể xếp. [Test hồi quy](../../../backend/tests/unit/planning/test_spatio_temporal_phase2_soft_optimization.py) kiểm cả trường hợp không còn ngày trống.

D08 (25 phút) và D13 (20 phút) đều tạo được bản nháp, không gặp lại `PlanInfeasibleError` trong hai lượt này. Cả hai có chuỗi dài nhất 5 ngày và không có nhiệm vụ bị chia qua ngày. D08 còn 18/52 nhiệm vụ chưa xếp, D13 còn 14/55. Cả 107 nhiệm vụ đều dài 30 phút. Hai lịch là **lịch một phần**, cần người học xác nhận trước khi áp dụng. Việc chia khối AI xuống dưới 30 phút cần thay đổi đặc tả.

## 4. Kiểm tra AI và điều kiện đóng M-07

Chạy [EXP-19](../../../scripts/experiments/exp_19_five_layer_roadmap_eval.py) với kịch bản tổng hợp, gateway Gemini thật trên máy local, hai kịch bản đồng thời mỗi đợt. Dữ liệu nghiệp vụ của thí nghiệm tách khỏi tài khoản người học. Bỏ qua kiểm tra HTTP của các URL. Cột thời gian là tổng tạo cột mốc và phân rã, không bao gồm bài kiểm tra hay báo cáo sau học.

| Kịch bản | MEDIUM | LOW |
|---|---:|---:|
| D01 Go, mục tiêu song ngữ | 55,65 giây | 51,16 giây |
| D02 Rust, mục tiêu tiếng Anh | 51,93 giây | 46,01 giây |

D01 và D02 được đo trước lần tinh chỉnh cuối cho phiên ngắn. Sau tinh chỉnh, D08 và D13 chạy đồng thời ở LOW mất lần lượt 25,66 và 58,54 giây. Riêng D13 mất 11,85 giây để tạo cột mốc và 46,69 giây để phân rã (tổng 58,54 giây, sát trần 60 giây của NFR-PERF-001 ngay cả khi chưa tính toàn bộ luồng SSE). Trong đợt chạy này, thời gian chờ dài nhất trước một yêu cầu đến mô hình là 13,28 giây với giới hạn 6 yêu cầu đồng thời. Các yêu cầu có thể chờ song song nên không cộng các khoảng chờ vào tổng thời gian. Cả sáu lượt kiểm tra Monthly Review đều dùng LLM và qua kiểm tra số liệu. Cả sáu lượt Prove Mode đều không đạt tiêu chí của bộ đánh giá. Chi phí ước tính từ bộ đo là 0,81 USD cho 91 lượt gọi, chưa đối chiếu hóa đơn.

Cấu hình mặc định của bước tạo cột mốc là `LOW`, có thể cấu hình lại. Các bước lập kế hoạch cho phép thử lại khi lỗi tạm thời và còn ngân sách thời gian. Không tăng timeout để tính đạt. Hai ca D01, D02 đều đạt kiểm tra cột mốc, Weekly Review và Monthly Review ở cả hai đợt. D02 còn hai nhiệm vụ mà bộ đánh giá yêu cầu học liền bị chia qua ngày. Với Prove Mode, bộ đánh giá không chấp nhận kết quả chấm câu trả lời mẫu mạnh ở cả hai kịch bản. Vì vậy không ghi nhận đạt toàn bộ 5 lớp.

### Tối ưu và đo lại độ trễ (EXP-20)

Hai nguyên nhân chính là chờ slot và chạy nối tiếp. Giới hạn 6 yêu cầu đồng thời khiến các cột mốc từ thứ 7, hoặc kịch bản chạy cùng lúc, phải đợi thêm một đợt khoảng 12 giây. Các phần của một cột mốc lớn còn chạy lần lượt.

- [Bộ phân rã](../../../backend/src/planning/application/services/milestone_scoped_decomposer.py) chạy song song các phần của một cột mốc, rồi gộp và nối phụ thuộc theo thứ tự cố định. Nếu kiểm tra toàn cột mốc không đạt, chỉ sinh lại phần cuối một lần.
- Giới hạn đồng thời tăng từ 6 lên 12. Thử 24 không nhanh hơn, một số yêu cầu chậm lên 19–24 giây. Trần thời gian của job vẫn tính theo 6 slot như NFR-PERF-001, không tăng timeout.
- Hai cột mốc sinh trùng tên nhiệm vụ không còn làm hỏng cả đề xuất. Tên trùng ở cột mốc sau được thêm “(Cột mốc N)”.

[EXP-20](../../../scripts/experiments/exp_20_planning_latency.py) chạy 18 mục tiêu × 2 lượt, hai kịch bản đồng thời, gateway thật trên máy local. [Kết quả](../../experiments/exp_20_planning_latency/summary.json) có 27/36 lượt hoàn tất. 9 lượt cuối (D10–D18, lượt 2) lỗi 503 vì tài khoản gateway hết hạn mức. Chi phí ước tính của các lượt hoàn tất là 2,31 USD.

| Tập so sánh | p50 | p95 | Lớn nhất | > 60 giây |
|---|---:|---:|---:|---:|
| EXP-19, 21 lượt có ở cả hai lần đo | 42,5 giây | 63,0 giây | 67,7 giây | 3 |
| EXP-20, cùng 21 lượt | 24,1 giây | 33,5 giây | 40,4 giây | 0 |
| EXP-20, toàn bộ 27 lượt | 24,6 giây | 38,3 giây | 57,0 giây | 0 |

Toàn bộ 27 lượt EXP-20 có 0 lượt > 60 giây (lớn nhất 57,0 giây ≤ 60 giây): 16 lượt tiêu chuẩn (≤ 6 cột mốc) lớn nhất 30,5 giây, còn 11 lượt lộ trình dài (≥ 7 cột mốc) lớn nhất 57,0 giây — là D15 (JLPT N3, 14 cột mốc, 180 nhiệm vụ), nằm dưới trần 60 giây và trong ngân sách nhiều đợt của NFR-PERF-001 (EVAL-07 và NFR-PERF-001 hiện đã thống nhất ở ngưỡng ≤ 60 giây cho lộ trình ≤ 6 cột mốc và ngân sách thích ứng cho lộ trình dài). Kiểm tra cột mốc đạt 27/27, kiểm tra lịch đạt 24/27 (EXP-19: 23/26). Ba lượt không đạt đều có nhiệm vụ cần học liền bị chia qua ngày.

### Đo lại EXP-19 ngày 24/12

Cả 36/36 lượt hoàn tất. Theo [EVAL-07](../../srs/srs.md#L1898) hiện hành, mục tiêu p95 ≤ 60 giây áp dụng cho lộ trình tối đa 6 cột mốc. 21 lượt thuộc nhóm này có p95 28,9 giây nên **đạt trên máy cục bộ**. Tính cả 15 lượt dài hơn, p95 là 53,3 giây và không lượt nào vượt ngân sách NFR-PERF-001. Xem [kết quả đầy đủ](../../experiments/exp_19_five_layer_eval_rerun_2026-12-24.md).

### Đo lại EXP-19 ngày 25/12

Đo được 35/36 lượt. 24 lượt có tối đa 6 cột mốc có p95 54,8 giây nên **đạt** mục tiêu ≤ 60 giây của EVAL-07 trên máy cục bộ. Tuy nhiên, có 1 lượt vượt trần 60 giây của NFR-PERF-001 khi gateway chậm (D10 lượt 1: 61,5 giây). Chi phí trung bình là 0,212 USD/lộ trình (tối đa 6 cột mốc, đạt mục tiêu ≤ 0,30 USD) và 0,041 USD/cột mốc (từ 7 cột mốc, đạt mục tiêu ≤ 0,05 USD) theo EVAL-08. Xem [kết quả đầy đủ](../../../docs_ute/07_minh_chung/tai_lieu_pdf/exp_19_five_layer_eval_rerun_2026-12-25.pdf).

DEF-T05 chỉ đóng sau khi đo trên bản triển khai đích. Giữ riêng số liệu SUS, TSR và nhận xét gốc khi thực hiện [vòng 2](../usability/protocol.md).

## 5. Kiểm tra hồi quy ngày 23/12/2026

| Phạm vi | Kết quả |
|---|---|
| Backend | `backend-static` đạt. `backend-tests` có 1.633 ca đạt và 1 ca bỏ qua trong lượt chính, thêm 1 ca hiệu năng đạt ở lượt riêng. Chạy lại riêng 41 ca HTTP đều đạt. Số này đã nằm trong tổng backend. |
| Frontend | `frontend-static` đạt lint, 1.131 ca Vitest và build production. Gói tải ban đầu vượt mức cảnh báo 47,67 kB. Kiểm tra hợp đồng OpenAPI đạt. |
| Trình duyệt | 7/7 ca Playwright trong `roadmap-detail`, `overdue-recovery` và `schedule-layout` đạt với API mô phỏng. Kiểm tra bổ sung tại 768px ở 4 trang của DEF-QA-008 cũng đạt. Chưa chạy toàn bộ E2E trên staging. |
