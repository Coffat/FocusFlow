# Bước 5 — Domain model (trích danh từ)

> **Đầu vào**: đặc tả 51 UC (`../03-specification/`), SRS §12.
> **Kỹ thuật**: gạch danh từ trong đặc tả → ứng viên lớp; động từ nối (có, gồm, đặt, xếp, ghi) → quan hệ; lọc theo Larman. Bội số hỏi hai chiều.
> **Đầu ra**: `domain-class-core.drawio` (20 lớp lõi, 28 enumeration), `domain-class-support.drawio` (16 lớp phụ trợ + 5 lớp lõi nhắc lại, 16 enumeration), mỗi file có `.png` cùng tên; và context map `domain-00`.
> **Ký hiệu**: `«entity»` có thuộc tính kèm kiểu; `«enumeration»` nền xanh nhạt; thoi đặc = composition (phần chết theo tổng thể); thoi rỗng = lớp giữ tham chiếu; nét đứt = phụ thuộc vào enumeration.

## 5.1 Ứng viên → Quyết định

| Danh từ trong đặc tả | Quyết định | Lý do |
|---|---|---|
| Người học, Quản trị viên, Người dùng | **User** (thuộc tính `role`) | Cùng dữ liệu định danh; khác nhau ở quyền, không ở cấu trúc → không tách lớp con. Actor ở bước 2 vẫn tách. |
| Hồ sơ thói quen | **LearnerProfile** | Có cấu trúc riêng, 1–0..1 với User. |
| Bộ nhớ người học, mục bộ nhớ | **LearnerMemoryItem** | Có vòng đời (PENDING/CONFIRMED/REJECTED), bằng chứng riêng. |
| Mức thành thạo khái niệm, lịch ôn | **LearnerConceptMastery** | Lưu xuyên nhiều Roadmap (Learner Model). |
| Thời gian rảnh, khung giờ | **Availability** + **AvailabilitySlot** | Khung giờ là "dòng" của cấu hình Mode B → tách lớp (composition). |
| Hạn ngạch AI, giữ chỗ | **AIQuota** + **AIQuotaReservation** | Giữ chỗ có trạng thái RESERVED/COMMITTED/RELEASED/EXPIRED. |
| Lượt gọi AI | **AIUsageLog** | Nguồn cho dashboard chi phí. |
| Đơn thanh toán, giao dịch | **PaymentTransaction** | Trùng nghĩa → một lớp. |
| Danh mục gói, bảng giá | **BillingPlanVersion** | Có phiên bản; đơn giữ `planSnapshot` (dữ liệu lịch sử). |
| Kết nối Google, khoảng bận | **CalendarConnection** | Khoảng bận là dữ liệu tạm lấy từ ngoài → không thành lớp. |
| Liên kết WebCal | **WebcalToken** | Chỉ lưu băm. |
| Thông báo | **Notification** | |
| Đồng ý xử lý dữ liệu | **UserConsent** | Mỗi lần thay đổi là một bản ghi (bằng chứng pháp lý). |
| Mục tiêu | **Goal** | |
| Câu hỏi làm rõ, câu trả lời | thuộc tính `clarificationContext` của Goal | Giá trị đơn gắn với Goal. |
| Tài liệu, đoạn tri thức | **KnowledgeSource** + **KnowledgeChunk** | Composition: đoạn chết theo nguồn. |
| Lộ trình | **Roadmap** | Thực thể cốt lõi 1 — *học gì*. |
| Cột mốc | **Milestone** | Composition trong Roadmap. |
| Khái niệm, tiên quyết khái niệm | **LearningConcept** + lớp liên kết **ConceptPrerequisite** | N–N tự tham chiếu có thuộc tính `relationType`. |
| Bản đề xuất, bản nháp | **ScheduleProposal** | Trùng nghĩa. |
| Lịch chính thức | **OfficialSchedule** | Thực thể cốt lõi 2 — *học khi nào*. |
| Khối lịch | **ScheduleBlock** | Mang `scheduledDuration`, tách khỏi `estimatedEffort` của Task. |
| Công việc, bài học, Task | **Task** | |
| Quan hệ tiên quyết | lớp liên kết **TaskDependency** | N–N Task–Task có `isMandatory`. |
| Phiên học | **StudySession** | |
| Task trong phiên, số phút phân bổ | lớp liên kết **SessionTask** | Thuộc tính thuộc về "dòng" phiên–Task. |
| Đúc kết, ghi chú nháp | **StudyNote** (`noteType`) | Khác loại, cùng cấu trúc. |
| Check-in hằng ngày | thuộc tính `dailyCheckin` của StudySession | 3 giá trị đơn. |
| Bài kiểm tra cột mốc | **MilestoneProof** | |
| Đánh giá tuần/tháng | **AIReview** (`reviewCycle`) | |
| Tạm dừng | **PauseRecord** | |
| Nhật ký thay đổi lịch | **ScheduleChangeLog** | |
| Cấu hình nhà cung cấp AI | **AIProviderConfig** | Khái niệm nghiệp vụ của Quản trị viên. |
| Nhật ký kiểm toán | **AuditLog** | BUSR-11. |
| Màn hình, nút, đồng hồ Pomodoro | **Loại** | Ngoài phạm vi miền (giao diện). |
| Backlog, Tiêu điểm hôm nay | **Loại** | Là *góc nhìn* trên Task (`scheduledDate = NULL`, Task hôm nay), không phải lớp. |
| OVERDUE, BLOCKED, STALLED, DORMANT | **Loại** (điều kiện dẫn xuất) | SRS §6.2: tính khi truy vấn. |
| Outbox, sự kiện đã xử lý, workflow run | **Loại khỏi domain** | Cơ chế kỹ thuật → xuất hiện ở design class (bước 8) và ERD (bước 9). |
| FocusFlow, Hệ thống | **Loại** | Tên hệ thống. |

## 5.2 Bội số đáng chú ý (đã hỏi hai chiều)

| Quan hệ | A → B | B → A |
|---|---|---|
| Goal – Roadmap | một Goal có 0..* Roadmap (Goal tạo trước, làm rõ xong mới sinh Roadmap; tạo lại sau lưu trữ) | một Roadmap thuộc đúng 1 Goal |
| Roadmap – OfficialSchedule | một Roadmap có 0..1 lịch chính thức (chưa Apply = 0) | một lịch thuộc đúng 1 Roadmap |
| Roadmap – ScheduleProposal | 0..* (nhiều loại; tối đa 1 DRAFT thường) | 1 |
| StudySession – Task | một phiên thực hiện 1..* Task | một Task có thể học qua 0..* phiên |
| Task – Task (micro-step) | một Task cha có 0..* Task con | một Task con có 0..1 Task cha |
| Milestone – LearningConcept | 0..* | 0..* |

## 5.3 Kiểm tra (theo IBM/Larman)

- Composition (thoi đặc) đặt ở phía tổng thể: Availability, AIQuota, KnowledgeSource, Roadmap, OfficialSchedule, StudySession. Lớp trỏ tới User dùng thoi rỗng ở phía giữ tham chiếu.
- Không có kế thừa trong domain: Learner/Administrator là vai trò (`role`).
- Chỉ ghi phương thức truy vấn nghiệp vụ có thật trong `domain/` (`isOverdue`, `isStalled`, `isDueForReview`, `weeklyRescheduleRemaining`, `isGraded`, `isActive`).
- `user_id`/`roadmap_id` lặp lại để kiểm quyền hoặc tăng tốc truy vấn (Roadmap, StudySession, MilestoneProof, KnowledgeSource, Task…) không vẽ thành quan hệ vì suy ra được qua Goal → Roadmap → Milestone.
