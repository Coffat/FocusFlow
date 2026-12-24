# PROJECT STATUS REPORT
## (BÁO CÁO TÌNH TRẠNG DỰ ÁN)

**Dự Án:** FocusFlow — Hệ thống hỗ trợ lập kế hoạch và thực thi lộ trình tự học thích ứng tích hợp AI  
**Kỳ Báo Cáo:** Tuần 13 - Từ ngày 20/11/2026 đến ngày 26/11/2026  
**Người Lập Báo Cáo:** Vũ Toàn Thắng (23110329) & Phan Đình Duẩn (23110192)  
**Gửi Đến:** ThS. Vũ Đình Bảo (Giảng viên Hướng dẫn — Khoa Công nghệ Thông tin, HCMUTE)  
**Ngày Gửi:** 27/11/2026  

---

### 1. EXECUTIVE SUMMARY (TỔNG QUAN ĐIỀU HÀNH)

Đánh giá tổng quan về "sức khỏe" dự án thông qua hệ thống đèn tín hiệu (RAG Status) sau khi đối chiếu kế hoạch WBS/Gantt và kết quả thực thi trong Tuần 13 (Hoàn tất **Phase 9 — Milestone 3.5** và công tác chuẩn bị môi trường vận hành cho giai đoạn thử nghiệm người dùng):

| Hạng mục | Trạng thái | Diễn giải ngắn gọn |
| :--- | :---: | :--- |
| **Tiến độ (Schedule)** | <span style="color:#f57c00">●</span> **Amber** | Hoàn thành đủ toàn bộ các hạng mục kiểm thử và đánh giá phi chức năng của Phase 9 (`9.1`–`9.4`), chính thức chốt **Milestone 3.5** đúng hạn (`26/11/2026`), đồng thời hoàn tất chuẩn hóa môi trường triển khai (`10.1`). Nhóm chủ động dời hoạt động thử nghiệm người dùng thực tế (`10.2`) và tổng hợp kết quả khảo sát (`10.3`) sang Tuần 14 để hoàn tất rà soát an toàn và độ ổn định trước khi mở cho người dùng. |
| **Phạm vi (Scope)** | <span style="color:#2e7d32">●</span> **Green** | Bám sát yêu cầu chức năng trong SRS v1.3 và kế hoạch WBS/Gantt, không phát sinh mở rộng phạm vi ngoài kế hoạch. Bản dùng thử sắp tới tập trung đúng phạm vi miễn phí (Closed Beta), tạm khóa tính năng thanh toán trực tuyến theo đúng định hướng thử nghiệm. |
| **Chất lượng (Quality)** | <span style="color:#2e7d32">●</span> **Green** | Toàn bộ hệ thống đã vượt qua các đợt kiểm thử chức năng, kiểm thử bảo mật, đánh giá hiệu năng chịu tải, kiểm tra khả năng truy cập/tương thích giao diện và diễn tập sao lưu — phục hồi dữ liệu; sẵn sàng đưa vào vận hành thử nghiệm. |
| **Rủi ro (Risk)** | <span style="color:#2e7d32">●</span> **Green** | Các vấn đề và rủi ro kỹ thuật mở từ Tuần 12 về cơ sở dữ liệu, hiệu năng xử lý lộ trình phức tạp và bảo mật đã được xử lý dứt điểm; rủi ro phụ thuộc cấu hình hạ tầng/secret bên ngoài đã được kiểm soát và bàn giao rõ sang hạng mục `10.1b` trong Tuần 14. Các công việc còn lại chủ yếu là vận hành triển khai và tổ chức thử nghiệm theo kế hoạch. |

**Chú thích:**
- <span style="color:#2e7d32">●</span> **Green (Xanh):** Ổn định, đúng tiến độ, không có vấn đề lớn cản trở.
- <span style="color:#f57c00">●</span> **Amber (Vàng):** Có rủi ro tiềm ẩn hoặc điều chỉnh nhẹ tiến độ có kiểm soát, cần theo dõi sát.
- <span style="color:#c62828">●</span> **Red (Đỏ):** Vấn đề nghiêm trọng, trượt hạn hoặc có lỗi chặn cần sự can thiệp ngay lập tức từ cấp trên.

---

### 2. HOẠT ĐỘNG ĐÃ HOÀN THÀNH TRONG KỲ (ACCOMPLISHMENTS)

Tuần 13 tập trung hoàn tất toàn bộ công tác kiểm thử, gia cố chất lượng phần mềm của **Phase 9 (Milestone 3.5)** và chuẩn hóa môi trường triển khai (`10.1`) theo kế hoạch WBS/Gantt:

| ID | Công việc / Hạng mục | Người phụ trách | Kết quả | Ghi chú |
| :---: | :--- | :---: | :---: | :--- |
| **9.1** | Mở rộng kiểm thử chức năng và kiểm thử luồng người dùng đầu-cuối | Phan Đình Duẩn | Hoàn thành | Bổ sung đầy đủ các kịch bản kiểm thử cho các luồng lập lộ trình, thực thi phiên học, thích ứng lịch học và tổng kết tuần; đảm bảo hệ thống vận hành ổn định, nhất quán giữa giao diện và dữ liệu. |
| **9.2** | Kiểm thử hiệu năng, độ trễ và tối ưu xử lý các mục tiêu học phức tạp | Vũ Toàn Thắng | Hoàn thành | Tối ưu quy trình xử lý tạo lộ trình cho các mục tiêu nhiều giai đoạn giúp giảm thiểu tình trạng chờ lâu; kiểm chứng khả năng chịu tải khi nhiều người dùng truy cập đồng thời đạt mức ổn định. |
| **9.3** | Kiểm thử và rà soát bảo mật toàn diện hệ thống | Vũ Toàn Thắng | Hoàn thành | Rà soát và gia cố toàn bộ các lớp bảo vệ gồm xác thực tài khoản, phân quyền truy cập, cô lập dữ liệu giữa các người dùng, giới hạn tần suất truy cập và kiểm soát an toàn tài liệu tải lên. |
| **9.4** | Đánh giá khả năng truy cập (Accessibility) và tương thích đa thiết bị | Phan Đình Duẩn | Hoàn thành | Kiểm tra và chuẩn hóa trải nghiệm hiển thị trên cả màn hình máy tính và thiết bị di động, đảm bảo tính dễ sử dụng, độ tương phản và luồng thao tác thống nhất trên toàn hệ thống. |
| **10.1** | Chuẩn hóa môi trường triển khai và quy trình sao lưu — phục hồi dữ liệu | Phan Đình Duẩn & Vũ Toàn Thắng | Hoàn thành | Hoàn thiện chuẩn hóa môi trường cục bộ và cơ sở dữ liệu, xử lý dứt điểm cảnh báo cơ sở dữ liệu từ tuần trước và diễn tập thành công quy trình sao lưu — khôi phục dữ liệu; phần triển khai lên máy chủ đám mây và cấu hình tên miền HTTPS cố định được tách sang hạng mục `10.1b` trong Tuần 14. |

---

### 3. KẾ HOẠCH THỰC HIỆN KỲ TỚI (PLANNED ACTIVITIES)

Danh sách công việc dự kiến trong **Tuần 14 (từ 27/11/2026 đến 03/12/2026)** — Chạy song song để chốt trọn vẹn **Milestone 4 (Thử nghiệm người dùng & Đánh giá)** và **Phase 11 (Báo cáo tổng kết & Chuẩn bị bảo vệ)**:

| ID | Công việc dự kiến | Người phụ trách | Deadline | Mức độ ưu tiên |
| :---: | :--- | :---: | :---: | :---: |
| **10.1b** | **Triển khai môi trường dùng thử (Closed Beta):** Đưa hệ thống lên máy chủ vận hành với đầy đủ cấu hình tên miền, gửi email xác thực, sao lưu định kỳ và giám sát hoạt động; hoàn thiện các tinh chỉnh giao diện cuối cùng trước khi mở thử nghiệm. | Phan Đình Duẩn & Vũ Toàn Thắng | 29/11/2026 | High |
| **10.2** | **Tổ chức thử nghiệm người dùng thực tế (Closed Beta UAT ≥ 10 người dùng):** Mời tối thiểu 10 người học sử dụng thực tế hệ thống theo trọn vẹn chu trình từ tạo lộ trình, thực thi phiên học, thích ứng lịch đến tổng kết tuần. | Vũ Toàn Thắng & Phan Đình Duẩn | 01/12/2026 | High |
| **10.3** | **Tổng hợp khảo sát SUS, 5 KPI nghiệm thu & chốt Milestone 4:** Thu thập phản hồi và điểm đánh giá mức độ hài lòng (SUS), đối chiếu 5 chỉ tiêu KPI của đồ án và tổng hợp các điểm cần cải thiện sau thử nghiệm. | Vũ Toàn Thắng | 02/12/2026 | High |
| **11.1** | **Hoàn thiện Báo cáo Đồ án tốt nghiệp & Slide bảo vệ:** Hoàn thành bản thảo đầy đủ báo cáo tổng kết (từ phân tích yêu cầu, thiết kế, hiện thực đến kết quả kiểm thử và UAT), xây dựng bộ slide thuyết trình và kịch bản demo bảo vệ. | Vũ Toàn Thắng & Phan Đình Duẩn | 03/12/2026 | High |

---

### 4. QUẢN LÝ VẤN ĐỀ & RỦI RO (ISSUES & RISKS)

Theo dõi các vấn đề trọng tâm đã đóng trong Tuần 13 và các rủi ro cần kiểm soát trong Tuần 14:

| Loại (Type) | Mô tả vấn đề / Rủi ro | Mức độ tác động | Kế hoạch giải quyết (Action Plan) | Người xử lý | Trạng thái |
| :---: | :--- | :---: | :--- | :---: | :---: |
| **Issue** | Cảnh báo không đồng nhất môi trường cơ sở dữ liệu và độ ổn định khi đóng gói triển khai. | Trung bình | Đã khởi tạo lại môi trường sạch, chuẩn hóa cấu hình vận hành và diễn tập sao lưu — phục hồi dữ liệu thành công. | Phan Đình Duẩn | **Closed** |
| **Risk** | Độ trễ cao khi AI xử lý các mục tiêu học phức tạp nhiều giai đoạn và nguy cơ nghẽn khi nhiều người truy cập cùng lúc. | Cao | Đã tối ưu quy trình chia nhỏ tác vụ xử lý theo từng giai đoạn và kiểm thử chịu tải đạt trạng thái ổn định. | Vũ Toàn Thắng | **Closed** |
| **Risk** | Phụ thuộc cấu hình hạ tầng/secret bên ngoài (`EMBEDDING_API_KEY` cho RAG live, domain HTTPS cố định cho Google Calendar live push webhook). | Trung bình | Kiểm soát bằng cấu hình dự phòng an toàn trong kiểm thử nội bộ và bàn giao trọn gói cấu hình secret/domain HTTPS lên máy chủ vận hành trong hạng mục `10.1b` đầu Tuần 14. | Phan Đình Duẩn & Vũ Toàn Thắng | **Controlled** |
| **Risk** | Phạm vi bản dùng thử chưa tích hợp cổng thanh toán trực tuyến thật. | Thấp | Chủ động giới hạn phiên bản thử nghiệm ở chế độ miễn phí (Closed Beta) và thông báo rõ phạm vi cho người tham gia đánh giá. | Phan Đình Duẩn & Vũ Toàn Thắng | **Controlled** |
| **Risk** | Khối lượng công việc Tuần 14 tập trung cao khi triển khai song song thử nghiệm người dùng (≥ 10 người) và hoàn thiện báo cáo + slide bảo vệ. | Trung bình | Đưa hệ thống lên môi trường dùng thử sớm trong hai ngày đầu tuần, chuẩn bị sẵn danh sách người tham gia thử nghiệm và phân chia viết song song các phần báo cáo ngay từ đầu tuần. | Vũ Toàn Thắng & Phan Đình Duẩn | **Open** |

---

### 5. CÁC MỐC QUAN TRỌNG SẮP TỚI (UPCOMING MILESTONES)

Theo dõi các mốc bàn giao chính (Deliverables) đối chiếu với tiến độ kế hoạch tổng thể:

| Mốc sự kiện (Milestone) | Ngày theo kế hoạch | Ngày thực tế / Dự kiến | Trạng thái |
| :--- | :---: | :---: | :---: |
| **Hoàn thành Thiết kế Kiến trúc & Database Diagram (Milestone 2)** | 08/10/2026 | 08/10/2026 | Completed |
| **Hoàn thành Sprint 1: Nền tảng, Xác thực & Cấu hình thời gian rảnh (Milestone 2.5)** | 22/10/2026 | 22/10/2026 | Completed |
| **Đóng Sprint 2: AI Planning & Approval Gate (bao gồm 6.3)** | 30/10/2026 | 30/10/2026 | Completed |
| **Hoàn thành Lát cắt lõi Sprint 3: 7.1–7.3 (Study Workspace & Overdue Recovery)** | 12/11/2026 | 12/11/2026 | Completed |
| **Hoàn thành Toàn diện Phase 7 & Phase 8: Bộ chức năng cốt lõi MVP & Tích hợp AI (Milestone 3)** | 21/11/2026 | 20/11/2026 | **Completed** |
| **Hoàn thành Phase 9: Kiểm thử phần mềm, Bảo mật & Đánh giá NFRs (Milestone 3.5)** | 26/11/2026 | 26/11/2026 | **Completed** |
| **Hoàn thành Triển khai Dùng thử & UAT ≥ 10 người dùng, SUS & 5 KPI (Milestone 4)** | 26/11/2026 | 02/12/2026 *(Dự kiến)* | **Rescheduled (Amber)** |
| **Hoàn thành Bản thảo Báo cáo Đồ án & Đồng bộ Hồ sơ thiết kế (Phase 11 — Milestone 5)** | 03/12/2026 | 03/12/2026 *(Dự kiến)* | **On-track** |
