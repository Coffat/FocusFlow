# Đặc tả Use Case — Phân hệ 4: Đánh giá học tập

> Quy ước như `01-account.md`. Số liệu định lượng luôn do **code tất định** tính; LLM chỉ diễn đạt/nhận xét và **không được thay đổi** lộ trình hay lịch (BUSR-12).
> Sơ đồ: `../02-use-case/uc-04-evaluation.puml`

---

## UC-EVAL-01 — Xem báo cáo tiến độ học tập

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học thấy tiến bộ thực chất của mình bằng số liệu và bằng chứng. |
| Mức | User-Goal |
| Actor chính | Người học |
| Tiền điều kiện | Đã đăng nhập. |
| Đảm bảo thành công | Hiển thị giờ tập trung, tỷ lệ hoàn thành Task, tỷ lệ tuân thủ kế hoạch (loại trừ ngày `PAUSED`), North Star WRLS, mức thành thạo khái niệm và dòng thời gian bằng chứng (đúc kết, kết quả kiểm chứng). |

**Luồng chính**
1. Người học mở “Tiến độ”, chọn lộ trình và khoảng thời gian.
2. HT tổng hợp phiên học, Task chính thức, kết quả kiểm chứng.
3. HT tính các chỉ số theo công thức FR-REPORT-001.
4. HT hiển thị thẻ chỉ số, biểu đồ, bảng thành thạo khái niệm và dòng thời gian bằng chứng.

**Luồng thay thế**
- 2a. Chưa có dữ liệu: HT hiển thị trạng thái trống và gợi ý bắt đầu phiên học.
- 4a. Có khái niệm đến hạn ôn: HT hiển thị nút “Lên lịch ôn” (UC-EVAL-03).

**Truy vết**: UC-19, FR-REPORT-001.

---

## UC-EVAL-02 — Làm bài kiểm tra cột mốc

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học chứng minh đã thực sự hiểu kiến thức của một cột mốc (Prove Mode). |
| Mức | User-Goal |
| Actor chính | Người học |
| Actor phụ | Nhà cung cấp LLM |
| Tiền điều kiện | 100% Task không hủy của Milestone (kể cả Task ôn tập) đã `COMPLETED`; Milestone chưa `PROVEN`; đã qua thời gian chờ làm lại. |
| Đảm bảo tối thiểu | Đáp án chuẩn (ground truth) không bao giờ gửi về client; quyết định ĐẠT/KHÔNG ĐẠT do code tất định. |
| Đảm bảo thành công | `MilestoneProof` được chấm; `proof_status` = `PROVEN` hoặc `NEEDS_REVIEW`; mức thành thạo khái niệm, lịch ôn Leitner và trạng thái đúc kết được cập nhật qua sự kiện. |

**Luồng chính**
1. Người học chọn “Kiểm chứng cột mốc”.
2. HT kiểm tra điều kiện bắt đầu.
3. Nếu còn đề chưa chấm, HT trả lại đề đó (sang bước 4). Nếu không, HT giữ chỗ hạn ngạch, gửi đặc tả Task/khái niệm và các đúc kết (dữ liệu không tin cậy) để Nhà cung cấp LLM sinh 3 câu hỏi theo vai trò: khái niệm, ví dụ, vận dụng.
4. HT lưu đề, hiển thị câu hỏi (không kèm đáp án).
5. Người học trả lời và nộp bài.
6. HT đánh dấu tất định câu trống hoặc ngắn hơn 15 ký tự (0 điểm).
7. HT yêu cầu Nhà cung cấp LLM chấm ngữ nghĩa từng câu theo ground truth.
8. HT quyết định kết quả: **ĐẠT** khi tổng ≥ 70 **và** mỗi vai trò ≥ 40% điểm của nó.
9. HT lưu kết quả, phân loại lỗi sai (4 nhóm), độ lệch tự tin, cập nhật mức thành thạo và lịch ôn Leitner, chốt hạn ngạch và phát sự kiện `MilestoneProofGradedEvent`.
10. HT hiển thị điểm, nhận xét, lỗi sai.

**Extension point**: `Kết quả cần ôn` (tại bước 10) — UC-EVAL-03.

**Luồng thay thế**
- 8a. KHÔNG ĐẠT: Milestone `NEEDS_REVIEW`; HT hiển thị thời điểm được làm lại (sau 24 giờ, câu hỏi mới) và đề nghị ôn bù.
- 9a. Đúc kết bị đánh giá `SUPERFICIAL/OFF_TOPIC/CONTRADICTORY`: đúc kết bị gắn `FLAGGED_SHALLOW`.

**Luồng ngoại lệ**
- 2a. Chưa đủ điều kiện / đang trong thời gian chờ / đã `PROVEN`: HT từ chối với lý do; kết thúc.
- 3a. LLM lỗi khi sinh đề: HT giải phóng giữ chỗ và dùng bộ câu hỏi tất định.
- 7a. LLM lỗi khi chấm: HT giải phóng giữ chỗ, giữ đề ở `READY`, cho phép nộp lại.

**Business Rules**: Prove Mode v2 (đề xuất v1.4 §2) · BR-EVAL-01 Milestone đã `PROVEN` không bị hạ cấp · MASTERED cần ≥ 2 lần đạt liên tiếp.
**Truy vết**: UC-20, FR-REPORT-003.

---

## UC-EVAL-03 — Lên lịch ôn tập khái niệm

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học xếp buổi ôn ngắn cho khái niệm yếu hoặc đến hạn ôn ngắt quãng. |
| Mức | User-Goal — `<<extend>>` UC-EVAL-02 tại `Kết quả cần ôn`; cũng khởi động từ danh sách khái niệm đến hạn (UC-EVAL-01). |
| Actor chính | Người học |
| Tiền điều kiện | Có khái niệm `NEEDS_REVIEW` hoặc `next_review_at` ≤ hôm nay; lộ trình `ACTIVE`. |
| Đảm bảo thành công | `ScheduleProposal(DRAFT, REVISION_INSERT)` với 1 Task ôn 20 phút ở khung giờ trống sớm nhất; chưa đổi lịch chính thức. |

**Luồng chính**
1. Người học chọn “Lên lịch ôn” cho một khái niệm.
2. HT tìm khung giờ trống sớm nhất phù hợp (bộ lập lịch tất định).
3. HT tạo bản nháp `REVISION_INSERT` (không chiếm chỗ bản nháp thông thường).
4. HT hiển thị bản nháp; Người học thực hiện UC-PLAN-05 để áp dụng (chế độ INCREMENTAL).

**Luồng ngoại lệ**
- 2a. Không còn khung giờ trống trong cửa sổ cho phép: HT đề nghị tăng thời gian rảnh hoặc chọn ngày thủ công.

**Truy vết**: UC-20, FR-REPORT-003 (Intelligent Revision), đề xuất v1.4 §2.

---

## UC-EVAL-04 — Thực hiện đánh giá cuối tuần

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học nhìn lại tuần học, hiểu điểm nghẽn và cam kết hành động đo được cho tuần mới. |
| Mức | User-Goal |
| Actor chính | Người học |
| Actor phụ | Nhà cung cấp LLM |
| Tiền điều kiện | Đã kết thúc ít nhất một tuần có lịch; còn hạn ngạch. |
| Đảm bảo thành công | `AIReview(WEEKLY)` lưu số liệu tất định, phản tư của Người học, nhận xét AI và tối đa 2 cam kết gắn chỉ số; cam kết tuần trước được chấm `AUTO_MET/AUTO_MISSED` hoặc tự đánh dấu. |

**Luồng chính**
1. Người học mở “Đánh giá tuần”.
2. HT tính số liệu tuần theo múi giờ và phạm vi lộ trình; xác định xu hướng (±10%) và điểm nghẽn chính.
3. HT chấm cam kết tuần trước.
4. HT hiển thị số liệu và 2–3 câu hỏi phản tư.
5. Người học trả lời phản tư.
6. HT giữ chỗ hạn ngạch, yêu cầu Nhà cung cấp LLM diễn đạt nhận xét từ số liệu đã tính.
7. HT kiểm tra nhận xét không mâu thuẫn số liệu (vd. không khen tiến bộ khi xu hướng giảm).
8. Người học chọn tối đa 2 cam kết đo được cho tuần mới.
9. HT lưu đánh giá, chốt hạn ngạch, phát sự kiện để cập nhật bộ nhớ người học.

**Luồng ngoại lệ**
- 6a. LLM lỗi/timeout: HT giải phóng giữ chỗ, vẫn lưu số liệu và phản tư, dùng văn bản tất định.
- 7a. Nhận xét mâu thuẫn số liệu: HT thay bằng văn bản tất định.

**Business Rules**: BUSR-12 (AI Review không thay đổi lịch).
**Truy vết**: UC-21, FR-REPORT-002, đề xuất v1.4 §3.

---

## UC-EVAL-05 — Xem đánh giá học tập tháng

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học thấy xu hướng dài hạn so với tháng trước. |
| Mức | User-Goal |
| Actor chính | Người học |
| Actor phụ | Nhà cung cấp LLM |
| Tiền điều kiện | Có dữ liệu ít nhất một tháng. |
| Đảm bảo thành công | `AIReview(MONTHLY)` gồm so sánh tháng trước, tỷ lệ giữ cam kết tuần trung bình, số lần Prove đạt/tổng, thay đổi số khái niệm PROFICIENT/MASTERED. |

**Luồng chính**
1. Người học mở “Đánh giá tháng” và yêu cầu tạo đánh giá.
2. HT tính số liệu tháng tất định.
3. HT yêu cầu Nhà cung cấp LLM diễn đạt nhận xét (có giữ chỗ hạn ngạch).
4. HT lưu và hiển thị đánh giá.

**Luồng thay thế**
- 1a. Đánh giá tháng đã tồn tại: HT hiển thị bản đã lưu, không gọi lại LLM.

**Business Rules**: BR-EVAL-02 Đánh giá tháng không đặt lại ngân sách dời lịch tuần.
**Truy vết**: FR-REPORT-004 — `GenerateMonthlyReviewUseCase`.
