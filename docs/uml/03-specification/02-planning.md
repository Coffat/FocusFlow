# Đặc tả Use Case — Phân hệ 2: Lập kế hoạch lộ trình

> Quy ước như `01-account.md`. Mọi lệnh gọi LLM đi qua Shared AI Harness Runtime và vòng đời hạn ngạch **RESERVE → COMMIT / RELEASE / EXPIRE** (BUSR-10); lỗi AI hoặc timeout 60 giây không trừ hạn ngạch (FR-AI-001/002). Ba thực thể cốt lõi được tách biệt: **Roadmap** (học gì), **Schedule** (học khi nào), **Learner Model** (học thế nào).
> Sơ đồ: `../02-use-case/uc-02-planning.puml`

---

## UC-PLAN-01 — Tạo mục tiêu học tập

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học biến ý định học thành mục tiêu đủ ngữ cảnh để lập lộ trình. |
| Mức | User-Goal |
| Actor chính | Người học |
| Actor phụ | Nhà cung cấp LLM |
| Tiền điều kiện | Đã đăng nhập; số lộ trình `ACTIVE` chưa vượt trần gói (OS-02). |
| Đảm bảo tối thiểu | Không tự sinh câu trả lời thay Người học; không trừ hạn ngạch khi AI lỗi. |
| Đảm bảo thành công | `Goal` và `Roadmap(INITIALIZED)` được tạo; ngữ cảnh làm rõ (facts, gaps, assumptions, provenance) được lưu với trạng thái `NOT_REQUIRED / ANSWERED / PARTIAL / SKIPPED`. |

**Luồng chính**
1. Người học nhập mô tả mục tiêu, ngày mục tiêu, quỹ giờ/tuần, trình độ hiện tại.
2. HT kiểm tra mô tả 10–500 ký tự, ngày mục tiêu ở tương lai, trần lộ trình `ACTIVE`.
3. HT tạo Goal và Roadmap `INITIALIZED`.
4. HT hợp nhất facts từ Goal, thời gian rảnh, Learner Model và xác định tối đa 3 khoảng trống thông tin quan trọng.
5. HT giữ chỗ hạn ngạch và yêu cầu Nhà cung cấp LLM sinh 0–3 câu hỏi làm rõ, mỗi câu gắn một khoảng trống.
6. HT hiển thị câu hỏi (trắc nghiệm hoặc trả lời ngắn).
7. Người học trả lời và chọn “Tiếp tục”.
8. HT lưu ngữ cảnh làm rõ, chốt hạn ngạch và chuyển sang sinh cột mốc (UC-PLAN-03).

**Luồng thay thế**
- 4a. Facts đã đủ: HT ghi `NOT_REQUIRED`, không gọi LLM; tới bước 8.
- 7a. Người học bỏ qua làm rõ: HT ghi `SKIPPED` cùng giả định mặc định; tới bước 8.
- 8a. Còn khoảng trống ưu tiên cao (`PARTIAL`/`CONTRADICTORY`): HT báo trước và hỏi tối đa **một** lượt bổ sung (giữ chỗ hạn ngạch riêng); quay lại bước 6.
- 1a. Người học đính kèm tài liệu: thực hiện UC-PLAN-02.

**Luồng ngoại lệ**
- 2a. Dữ liệu không hợp lệ: HT báo lỗi; quay lại bước 1.
- 2b. Đã đạt trần lộ trình: HT từ chối, gợi ý lưu trữ lộ trình cũ (UC-PLAN-08) hoặc nâng cấp (UC-ACC-10); kết thúc.
- 5a. Hết hạn ngạch: HT thông báo, đề nghị nâng cấp hoặc lập kế hoạch thủ công (UC-PLAN-07).
- 5b. LLM lỗi/timeout sau 2 lần thử: HT giải phóng giữ chỗ, cho phép bỏ qua làm rõ hoặc chuyển thủ công.

**Business Rules**: BUSR-01, BUSR-05, BUSR-10 · BR-PLAN-01 Ngày mục tiêu mặc định 12 tuần chỉ là `ASSUMED` cho tới khi Người học xác nhận.
**Truy vết**: UC-07, FR-GOAL-001, FR-GOAL-002.

---

## UC-PLAN-02 — Nạp tài liệu học tập

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học cung cấp tài liệu riêng để AI lập lộ trình và đặt câu hỏi bám sát nguồn. |
| Mức | User-Goal |
| Actor chính | Người học |
| Actor phụ | Nhà cung cấp LLM (tạo vector nhúng) |
| Tiền điều kiện | Đã có Goal. |
| Đảm bảo tối thiểu | URL trỏ vào mạng nội bộ bị chặn; nội dung tài liệu luôn được coi là dữ liệu không tin cậy. |
| Đảm bảo thành công | `KnowledgeSource` ở trạng thái `INDEXED` với các `KnowledgeChunk` có chỉ mục toàn văn và vector. |

**Luồng chính**
1. Người học tải tệp (PDF/DOCX/TXT/Markdown ≤ 20 MB) hoặc nhập URL công khai.
2. HT kiểm tra định dạng, dung lượng; với URL thì phân giải DNS và chặn dải IP nội bộ (SSRF).
3. HT tính mã băm nội dung, tạo nguồn `PENDING` và đưa vào hàng xử lý nền.
4. HT phản hồi “Đang xử lý” kèm trạng thái theo dõi.
5. HT (nền) bóc tách văn bản, chia đoạn, yêu cầu tạo vector nhúng, lập chỉ mục toàn văn.
6. HT chuyển nguồn sang `INDEXED`; Người học thấy trạng thái mới khi xem danh sách nguồn.

**Luồng ngoại lệ**
- 2a. Sai định dạng / quá dung lượng / URL nội bộ: HT từ chối với lý do; kết thúc.
- 5a. Bóc tách thất bại: HT chuyển `FAILED`; nội dung nghi độc hại chuyển `QUARANTINED`.

**Business Rules**: BR-PLAN-02 Đoạn tri thức luôn được bọc trong `<untrusted_knowledge_context>` khi đưa vào prompt.
**Truy vết**: UC-07, FR-GOAL-003.

---

## UC-PLAN-03 — Sinh cột mốc lộ trình bằng AI

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học có danh sách cột mốc (Milestone – Cấp 1) phù hợp phạm vi và được chính mình duyệt. |
| Mức | User-Goal |
| Actor chính | Người học |
| Actor phụ | Nhà cung cấp LLM |
| Tiền điều kiện | Goal đã hoàn tất làm rõ; còn hạn ngạch AI. |
| Đảm bảo tối thiểu | Không sinh công việc chi tiết khi Milestone chưa được duyệt. |
| Đảm bảo thành công | Milestones `APPROVED` với `sequence_order` liên tục, kết quả học tập, tiêu chí hoàn thành, khái niệm yêu cầu. |

**Luồng chính**
1. Người học yêu cầu sinh cột mốc.
2. HT giữ chỗ hạn ngạch, dựng ngữ cảnh (Goal, làm rõ, Learner Model, tài liệu RAG).
3. HT yêu cầu Nhà cung cấp LLM sinh danh sách Milestone theo schema.
4. HT kiểm định tất định: đủ trường, thứ tự liên tục, không trùng khái niệm, không đảo thứ tự tiên quyết khái niệm.
5. HT chốt hạn ngạch và hiển thị bản nháp Milestone.
6. Người học thêm / sửa / xóa / sắp xếp lại Milestone.
7. Người học chọn “Duyệt cột mốc”.
8. HT kiểm tra lại danh sách và lưu Milestones `APPROVED`; mở bước tạo đề xuất lịch (UC-PLAN-04).

**Luồng thay thế**
- 4a. Vi phạm kiểm định: HT gửi danh sách lỗi cho LLM tự sửa (tối đa 2 vòng, cùng giữ chỗ); quay lại bước 4.

**Luồng ngoại lệ**
- 4b. Vẫn vi phạm sau 2 vòng hoặc timeout 60 giây: HT giải phóng giữ chỗ, cho phép thử lại hoặc lập kế hoạch thủ công (UC-PLAN-07).
- 8a. Danh sách rỗng hoặc thứ tự không hợp lệ: HT từ chối duyệt; quay lại bước 6.

**Truy vết**: UC-07, FR-PLAN-001, FR-AI-001, FR-AI-002.

---

## UC-PLAN-04 — Tạo đề xuất lịch học bằng AI

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học nhận bản nháp lộ trình chi tiết (Task) và thời gian biểu (ScheduleBlock) khả thi để xem xét. |
| Mức | User-Goal |
| Actor chính | Người học |
| Actor phụ | Nhà cung cấp LLM |
| Tiền điều kiện | Milestones `APPROVED`; đã cấu hình thời gian rảnh; còn hạn ngạch. |
| Đảm bảo tối thiểu | Không ghi vào `OfficialSchedule`; đề xuất lỗi không được lưu. |
| Đảm bảo thành công | `ScheduleProposal(DRAFT)` kèm Task, ScheduleBlock, chỉ số khả thi (`FEASIBLE / PARTIAL`) và trích dẫn tài liệu. |

**Luồng chính**
1. Người học chọn “Tạo đề xuất lịch”.
2. HT tính năng lực rảnh còn lại (Unified Availability) sau khi trừ lịch các lộ trình khác và thời gian bận ngoại vi.
3. HT giữ chỗ hạn ngạch và yêu cầu Nhà cung cấp LLM phân rã Milestone thành Task (30–120 phút) kèm phụ thuộc và tài liệu.
4. Bộ lập lịch tất định xếp Task vào ScheduleBlock theo 5 quy tắc Schedule Resilience và tính khả thi.
5. HT thực hiện **UC-PLAN-09 Kiểm định lịch học**.
6. HT chốt hạn ngạch, lưu `ScheduleProposal(DRAFT)` (loại `INITIAL_SCHEDULE`).
7. HT hiển thị bản nháp gắn nhãn “Bản đề xuất”, chỉ số khả thi và trích dẫn.

**Extension point**: `Cấu hình kịch bản` (tại bước 1) — UC-PLAN-06.

**Luồng thay thế**
- 1a. Người học chọn “Tối ưu lại lịch” (thường sau khi đổi thời gian rảnh, UC-ACC-06): HT bỏ qua bước 3 (không gọi LLM, giữ nguyên Roadmap), chỉ chạy lại bước 4–7 với loại `SCHEDULE_ONLY_REOPTIMIZE`.
- 5a. Kiểm định Tầng 1–2 thất bại: HT gửi lỗi cho LLM tự sửa tối đa 2 vòng; quay lại bước 4.
- 7a. Khả thi `PARTIAL`: HT yêu cầu Người học chọn: giữ phần còn lại ở Backlog / chỉnh Task / thu hẹp phạm vi (`FIT_CAPACITY`, quay lại UC-PLAN-03).

**Luồng ngoại lệ**
- 3a. Hết hạn ngạch: HT thông báo; kết thúc.
- 5b. Thất bại sau 2 vòng hoặc quá ngân sách thời gian của job (cơ sở 60 giây, nới tối đa 300 giây khi có nhiều Milestone): HT giải phóng giữ chỗ, không lưu bản nháp, đề nghị thử lại hoặc thủ công.
- 7b. Khả thi `INFEASIBLE` (phát hiện trước bước 6): HT báo lỗi `PLAN_INFEASIBLE`, giải phóng giữ chỗ (nếu có) và không lưu bản nháp.

**Business Rules**: BUSR-02, BUSR-03, BUSR-05 · BR-PLAN-03 Mỗi lộ trình tối đa 1 bản nháp DRAFT thông thường; bản mới thay thế bản cũ (`DISCARDED`).
**Truy vết**: UC-08, FR-PLAN-002.

---

## UC-PLAN-05 — Áp dụng đề xuất lịch học

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học chủ động biến một bản đề xuất thành lịch học chính thức. |
| Mức | User-Goal |
| Actor chính | Người học |
| Tiền điều kiện | Có `ScheduleProposal(DRAFT)` thuộc Người học (từ UC-PLAN-04, 06, 07, UC-ADAPT-03, 04, UC-EVAL-03). |
| Đảm bảo tối thiểu | `OfficialSchedule` không đổi nếu kiểm định thất bại hoặc Người học không áp dụng. |
| Đảm bảo thành công | Proposal `APPLIED`; `OfficialSchedule` được tạo/cập nhật theo chính sách Merge / Future Shift (OS-03); `ScheduleChangeLog` được ghi; Roadmap `ACTIVE`. |

**Luồng chính**
1. Người học xem bản nháp và bảng so sánh với lịch hiện tại.
2. Người học tùy chọn chỉnh Task (ngày, thời lượng 15–240 phút, thứ tự, xóa).
3. Người học chọn “Áp dụng”.
4. HT thực hiện **UC-PLAN-09 Kiểm định lịch học** (lần cuối, tại backend).
5. HT áp dụng trong một giao dịch: tạo/cập nhật `OfficialSchedule`, ghi `ScheduleChangeLog`, chuyển Proposal `APPLIED`, Roadmap `INITIALIZED → ACTIVE` (nếu lần đầu).
6. HT thông báo thành công và mở Lịch học chính thức.

**Luồng thay thế**
- 4a. Có Soft Overflow (task cuối ngày Mode B vượt ≤ 30 phút): HT hiển thị cảnh báo số phút tràn; Người học xác nhận → tiếp bước 5; từ chối → quay lại bước 2.
- 4b. Đề xuất `PARTIAL`: HT yêu cầu xác nhận `confirm_partial_schedule`, tính lại khả thi theo thời gian rảnh mới nhất.
- 5a. Proposal loại phục hồi quá hạn (`AI_RECOVERY`): HT trừ 1 lượt ngân sách dời lịch tuần và tăng `reschedule_count` cho Task bị dời.
- 5b. Proposal loại ôn tập (`REVISION_INSERT`, chế độ INCREMENTAL): HT chỉ **thêm** Task REVISION và block được bảo vệ, không ghi đè lịch hiện có.
- 3a. Người học không áp dụng: Proposal vẫn là `DRAFT`, lịch chính thức giữ nguyên; HT chuyển bản nháp sang `DISCARDED` khi có bản mới thay thế hoặc dữ liệu lập lịch (Milestone, thông tin lộ trình, thời gian rảnh) thay đổi.

**Luồng ngoại lệ**
- 4c. Vi phạm ràng buộc cứng (quá tải, DAG, trùng lịch, vượt trần lộ trình): HT từ chối với danh sách vi phạm; quay lại bước 2.
- 4d. Proposal đã hết hiệu lực (đã có bản mới hoặc đã áp dụng): HT báo lỗi xung đột; kết thúc.

**Business Rules**: BUSR-02, BUSR-04, OS-03.
**Truy vết**: UC-08, UC-23, UC-24, FR-PLAN-003, FR-ADAPT-002.

---

## UC-PLAN-06 — Mô phỏng kịch bản What-if

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học xem lịch sẽ thay đổi thế nào nếu giả định khác (ít giờ hơn, muốn xong sớm hơn…). |
| Mức | User-Goal — `<<extend>>` UC-PLAN-04 tại `Cấu hình kịch bản`, điều kiện: Người học chọn “Thử nhịp học khác”. |
| Actor chính | Người học |
| Tiền điều kiện | Lộ trình `ACTIVE`, còn Task chưa xong. |
| Đảm bảo thành công | `ScheduleProposal(DRAFT, WHAT_IF_SIMULATION)` cùng so sánh với lịch hiện tại; `OfficialSchedule` không đổi cho tới khi Người học Apply (UC-PLAN-05). |

**Luồng chính**
1. Người học chọn “Thử nhịp học khác”, nhập số phút học mỗi ngày (30–480) và/hoặc ngày mục tiêu mới.
2. HT dựng giờ rảnh theo giả định, không lưu vào cấu hình thật. Mode A thay hạn mức các ngày rảnh; Mode B giới hạn số phút trong các khung đã khai báo.
3. Bộ xếp lịch tất định xếp lại các Task chưa xong và lưu bản nháp `WHAT_IF_SIMULATION`. HT không gọi LLM và không trừ lượt AI.
4. HT hiển thị ngày xong hiện tại, ngày xong dự kiến, độ lệch, số ngày trước hạn và số bài chưa có chỗ.

**Luồng thay thế**
- 1a. Đang có bản nháp loại khác chưa áp dụng: HT báo 409 (UNAPPLIED_DRAFT_EXISTS), chỉ thay khi Người học đồng ý.
- 4a. Người học muốn dùng kịch bản: thực hiện UC-PLAN-05; HT kiểm định lại với giờ rảnh thật và chỉ khi đó mới lưu ngày mục tiêu mới.
- 4b. Kịch bản cần nhiều giờ hơn giờ rảnh thật: HT khóa nút Áp dụng, mời cập nhật giờ rảnh trước.

**Luồng ngoại lệ**
- 1b. Không nhập giả định nào, hoặc ngày mục tiêu không sau hôm nay: HT từ chối, không tạo bản nháp.

**Truy vết**: UC-08, FR-PLAN-002 (What-if).

---

## UC-PLAN-07 — Tạo lộ trình thủ công

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học tự thiết kế lộ trình mà không cần AI (hoặc khi AI gián đoạn). |
| Mức | User-Goal |
| Actor chính | Người học |
| Tiền điều kiện | Đã đăng nhập; chưa vượt trần lộ trình `ACTIVE`. |
| Đảm bảo thành công | Cột mốc và `ScheduleProposal(DRAFT)` thủ công hợp lệ được lưu; Roadmap `ACTIVE` sau khi Người học Apply (UC-PLAN-05); không tiêu hạn ngạch AI. |

**Luồng chính**
1. Người học nhập tên mục tiêu, ngày mục tiêu.
2. Người học tạo các Milestone.
3. Người học thêm Task (tên, thời lượng 15–240 phút, ngày học hoặc để Backlog, phụ thuộc).
4. Người học chọn “Lưu”.
5. HT thực hiện **UC-PLAN-09 Kiểm định lịch học**.
6. HT lưu Milestones và `ScheduleProposal(DRAFT)`.
7. Người học áp dụng bản nháp qua UC-PLAN-05; khi đó `OfficialSchedule` được ghi và Roadmap chuyển `ACTIVE`.

**Luồng ngoại lệ**
- 5a. Vi phạm kiểm định: HT hiển thị vi phạm theo ngày/Task; quay lại bước 3.

**Truy vết**: UC-09, FR-PLAN-004.

---

## UC-PLAN-08 — Quản lý lộ trình

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học theo dõi danh mục lộ trình, sửa thông tin và lưu trữ lộ trình không còn theo đuổi. |
| Mức | User-Goal |
| Actor chính | Người học |
| Tiền điều kiện | Đã đăng nhập. |
| Đảm bảo thành công | Thông tin lộ trình được cập nhật hoặc lộ trình chuyển `ARCHIVED` (chỉ đọc; Task giữ nguyên trạng thái và ngày học, không còn chiếm slot khi xếp lộ trình khác). |

**Luồng chính**
1. Người học mở danh mục lộ trình.
2. HT hiển thị các lộ trình kèm tiến độ %, hạn chót, trạng thái và số `ACTIVE`/trần gói.
3. Người học chọn một lộ trình và sửa tên hoặc ngày mục tiêu.
4. HT kiểm tra lộ trình chưa ở trạng thái kết thúc và ngày mục tiêu ở tương lai.
5. HT lưu và cập nhật danh mục.

**Luồng thay thế**
- 3a. Người học chọn “Lưu trữ”: HT yêu cầu xác nhận; khi xác nhận, chuyển lộ trình `INITIALIZED`/`ACTIVE`/`PAUSED` sang `ARCHIVED` (chỉ đọc), giữ nguyên Task, không tính slot của lộ trình khi xếp lịch cho lộ trình khác, ngừng quét quá hạn.
- 3b. Người học chỉ xem chi tiết (Milestone, Task, lịch sử thay đổi lịch).

**Luồng ngoại lệ**
- 4a. Lộ trình `COMPLETED`/`ARCHIVED`: HT từ chối (chỉ đọc).
- 4b. Ngày mục tiêu ở quá khứ: HT từ chối; quay lại bước 3.

**Truy vết**: UC-10, FR-PLAN-006, §6.1.

---

## UC-PLAN-09 — Kiểm định lịch học «subfunction»

| Mục | Nội dung |
|---|---|
| Mục tiêu | Bảo đảm mọi lịch ghi vào hệ thống thỏa ràng buộc cứng bằng **logic tất định** (không dùng LLM để quyết định). |
| Mức | Subfunction — được `<<include>>` bởi UC-PLAN-04, 05, 07, 10 và UC-EXEC-02. Bản nháp của UC-PLAN-06, UC-ADAPT-03, 04 được kiểm ràng buộc cứng khi tạo và kiểm đủ khi Apply. Domino Shift (UC-ADAPT-01/02) chỉ dùng Tầng 2, gọi qua DominoShiftOrchestrator. |
| Đầu vào | Tập Task/ScheduleBlock dự kiến, lộ trình đích, Người học. |
| Đầu ra | `PASS` / `PASS_WITH_SOFT_OVERFLOW` (kèm số phút) / `FAIL` (danh sách `ConstraintViolation`), kèm góp ý sư phạm (nếu có). |

**Luồng chính**
1. **Tầng 1 – Cấu trúc**: kiểm tra schema, định dạng ngày giờ, Task/Milestone thuộc đúng lộ trình và đúng `user_id`.
2. **Tầng 2 – Ràng buộc cứng**:
   1. Tổng thời lượng/ngày và /tuần ≤ thời gian rảnh Mode A; block nằm trong khung giờ Mode B (BUSR-03).
   2. Không trùng lịch với `OfficialSchedule` các lộ trình khác và thời gian bận ngoại vi (BUSR-05).
   3. Đồ thị phụ thuộc không chu trình; Task hậu kế không xếp trước Task tiền đề (FR-TASK-003).
   4. Thời lượng Task trong khoảng cho phép (AI 30–120, thủ công 15–240 phút).
3. **Tầng 3 – Tham vấn sư phạm** (chỉ với đề xuất AI): đánh giá nhẹ, timeout 10 giây, *fail-open*.
4. Trả về kết quả `PASS`.

**Luồng thay thế**
- 2.1a. Task cuối ngày Mode B tràn 1–30 phút: trả về `PASS_WITH_SOFT_OVERFLOW` (BUSR-04) — UC gọi phải xin xác nhận.
- 3a. Tầng 3 lỗi/timeout: bỏ qua, ghi cảnh báo, vẫn `PASS`.

**Luồng ngoại lệ**
- 1a / 2a. Có vi phạm ở Tầng 1–2: gộp vi phạm của cả hai tầng, trả về `FAIL` với mã lỗi, ví dụ MODE_A_DAILY_QUOTA_EXCEEDED, OUTSIDE_AVAILABILITY_SLOT, TASK_TIME_OVERLAP, DEPENDENCY_CYCLE_DETECTED, DEPENDENCY_TEMPORAL_ORDER_VIOLATION, PLAN_INFEASIBLE.

**Truy vết**: UC-12, FR-PLAN-005, ADR-009.

---

## UC-PLAN-10 — Quản lý công việc học tập

| Mục | Nội dung |
|---|---|
| Mục tiêu | Người học điều chỉnh danh sách Task và quan hệ tiên quyết của lộ trình đang chạy. |
| Mức | User-Goal |
| Actor chính | Người học |
| Tiền điều kiện | Lộ trình `ACTIVE` hoặc `PAUSED`. |
| Đảm bảo thành công | Task được thêm/sửa/hủy hoặc quan hệ tiên quyết được thêm/xóa; đồ thị vẫn là DAG; lịch vẫn hợp lệ. |

**Luồng chính**
1. Người học mở danh sách Task của lộ trình.
2. Người học thêm mới hoặc sửa Task (tên, mô tả, thời lượng 15–240 phút, ngày học, khái niệm liên quan).
3. HT thực hiện **UC-PLAN-09 Kiểm định lịch học**.
4. HT lưu Task và ghi `ScheduleChangeLog` nếu ngày học thay đổi.

**Luồng thay thế**
- 2a. Thêm quan hệ tiên quyết A → B: HT kiểm tra không tạo chu trình và B không xếp trước A; lưu quan hệ.
- 2b. Xóa quan hệ tiên quyết: HT xóa và tính lại trạng thái `BLOCKED` của Task hậu kế.
- 2c. Hủy Task chưa hoàn thành: HT chuyển `CANCELLED`, giải phóng slot.

**Luồng ngoại lệ**
- 3a. Vi phạm (thời lượng, quá tải, chu trình `ERR_CYCLIC_DEPENDENCY`): HT từ chối, chỉ ra Task gây lỗi; quay lại bước 2.

**Truy vết**: UC-11, FR-TASK-001, FR-TASK-003.
