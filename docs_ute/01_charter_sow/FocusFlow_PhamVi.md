# PHẠM VI THỰC HIỆN CỦA ĐỀ TÀI

**TIỂU LUẬN CHUYÊN NGÀNH**  
**FOCUSFLOW — HỆ THỐNG HỖ TRỢ LẬP KẾ HOẠCH VÀ THỰC THI LỘ TRÌNH TỰ HỌC THÍCH ỨNG TÍCH HỢP AI (FOCUSFLOW)**  
**HỌC KỲ 1 – NĂM HỌC 2026 – 2027**  
**GVHD:** ThS. Vũ Đình Bảo  
**Sinh viên thực hiện:**  
- 23110329 — Vũ Toàn Thắng  
- 23110192 — Phan Đình Duẩn  

*Tp. Hồ Chí Minh, tháng 11 năm 2026*

---

## DANH MỤC TỪ VIẾT TẮT

| Ký hiệu viết tắt | Thuật ngữ gốc (Tiếng Anh) | Diễn giải tiếng Việt |
| :--- | :--- | :--- |
| AI | Artificial Intelligence | Trí tuệ nhân tạo |
| AI RMF | Artificial Intelligence Risk Management Framework | Khung quản trị rủi ro Trí tuệ nhân tạo (NIST) |
| API | Application Programming Interface | Giao diện lập trình ứng dụng |
| CI/CD | Continuous Integration / Continuous Delivery | Tích hợp liên tục và triển khai liên tục |
| GDPR | General Data Protection Regulation | Quy định chung về bảo vệ dữ liệu cá nhân |
| KPI | Key Performance Indicator | Chỉ số đo lường hiệu quả nghiệp vụ |
| LLM | Large Language Model | Mô hình ngôn ngữ lớn |
| LMS | Learning Management System | Hệ thống quản lý học tập trực tuyến |
| MVS | Minimum Viable Session | Phiên học khả thi tối thiểu |
| NFR | Non-Functional Requirement | Yêu cầu phi chức năng |
| RAG | Retrieval-Augmented Generation | Tạo sinh tăng cường truy xuất học liệu |
| SRL | Self-Regulated Learning | Mô hình tự điều chỉnh quá trình học tập (Zimmerman) |
| SUS | System Usability Scale | Thang đo chuẩn hóa đánh giá khả năng sử dụng hệ thống |
| UAT | User Acceptance Testing | Kiểm thử chấp nhận của người dùng cuối |

---

## CHƯƠNG 1. ĐỊNH HƯỚNG PHẠM VI VÀ ĐỐI TƯỢNG TƯƠNG TÁC

### 1.1. Ranh giới giải pháp và mô hình ba thực thể cốt lõi

Tiếp nối các mục tiêu và chỉ số đo lường đã xác lập trong báo cáo *Mục tiêu của đề tài*, văn bản này xác định ranh giới thực hiện của hệ thống **FocusFlow** (*FocusFlow Learning Intelligence Harness*). Đề tài tập trung phát triển một ứng dụng web tương thích đa thiết bị (responsive web application) nhằm hỗ trợ cá nhân tự học tổ chức xuyên suốt chu trình sáu bước (*Understand → Plan → Schedule → Adapt → Learn → Improve*), gắn kết trực tiếp với ba pha của mô hình tự điều chỉnh học tập Self-Regulated Learning (SRL) do Zimmerman đề xuất [1], [3]. Việc xác định rõ phạm vi ngay từ đầu giúp bảo đảm tính truy vết xuyên suốt giữa nhu cầu người học, thiết kế hệ thống và tiêu chí nghiệm thu theo chuẩn kỹ nghệ yêu cầu [6].

Về mặt kiến trúc nghiệp vụ, phạm vi hệ thống được xây dựng xoay quanh sự phân tách độc lập của ba thực thể cốt lõi: **(1) Roadmap** xác định nội dung cần học, cấu trúc cột mốc, nhiệm vụ và thứ tự tiên quyết; **(2) Schedule** xác định thời điểm phân bổ các khối giờ học phù hợp với quỹ thời gian thực tế, cho phép tối ưu hóa lại lịch học khi lịch bận thay đổi mà không phải sinh lại toàn bộ lộ trình; và **(3) Learner Model** lưu giữ hồ sơ, bộ nhớ học tập có cấu trúc và mức độ thành thạo kiến thức xuyên suốt nhiều lộ trình để phục vụ cá nhân hóa bền vững [1], [4].

Một nguyên tắc xuyên suốt trong phạm vi đề tài là sự phân tách rõ ràng giữa năng lực suy luận ngữ nghĩa của Trí tuệ nhân tạo (AI) và bộ máy lập lịch tất định. AI chỉ đảm nhận các tác vụ cần hiểu ngữ cảnh như làm rõ mục tiêu, phân rã lộ trình, trích xuất học liệu, gợi ý phản tư và sinh bản đề xuất lịch trình ở trạng thái nháp (*Schedule Proposal*). Toàn bộ ràng buộc cứng về thời gian, thứ tự tiên quyết và khả năng đáp ứng được kiểm định bằng quy tắc xác định; lịch học chính thức (*Official Schedule*) chỉ được ghi nhận sau khi người học xem xét và chủ động phê duyệt (*Apply*). Cách tiếp cận này bảo đảm tính minh bạch, khả năng giải trình và quyền kiểm soát của con người phù hợp với khung quản trị rủi ro AI [5].

### 1.2. Đối tượng sử dụng và tác nhân tương tác

Hệ thống phục vụ trực tiếp nhóm người tự học cá nhân (chủ yếu là sinh viên công nghệ, người chuyển ngành và người ôn luyện kỹ năng chuyên môn có quỹ thời gian biến động), đồng thời cung cấp cổng quản trị tối giản cho người vận hành và kết nối có kiểm soát với bốn nhóm dịch vụ bên ngoài. Toàn bộ tác nhân tương tác nằm ngoài biên giới hệ thống được tổng hợp tại **Bảng 1.1**.

**Bảng 1.1.** Tổng hợp các nhóm tác nhân tương tác với hệ thống FocusFlow

| Nhóm tác nhân | Tác nhân | Vai trò và phạm vi tương tác chính |
| :--- | :--- | :--- |
| **Người dùng trực tiếp** | Khách vãng lai | Tìm hiểu thông tin giới thiệu sản phẩm trên các trang công khai và thực hiện đăng ký tài khoản mới. |
| | Người học (Learner) | Tác nhân trung tâm của hệ thống; thiết lập hồ sơ, quỹ thời gian rảnh, mục tiêu học tập, duyệt đề xuất lộ trình và lịch học, thực thi phiên học, ghi nhận phản tư, đồng bộ lịch cá nhân và quản lý gói sử dụng (gói Miễn phí và gói Nâng cao với định mức lộ trình và lượt AI tương ứng). |
| | Quản trị viên (Administrator) | Vận hành cổng quản trị tối giản để quản lý tài khoản, điều chỉnh hạn ngạch AI, đối soát trạng thái giao dịch và giám sát tình trạng hoạt động chung của hệ thống; không can thiệp vào nội dung học riêng tư của người học. |
| **Dịch vụ bên ngoài** | Nhà cung cấp mô hình AI | Cung cấp năng lực suy luận ngôn ngữ lớn theo định dạng dữ liệu có cấu trúc phục vụ làm rõ mục tiêu, sinh lộ trình, kiểm chứng kiến thức và tổng kết tuần. |
| | Cổng thanh toán thử nghiệm | Hỗ trợ luồng nâng cấp gói sử dụng trên môi trường thử nghiệm (sandbox) qua mã thanh toán có thời hạn và cơ chế xác thực phản hồi giao dịch. |
| | Dịch vụ lịch ngoại vi | Cung cấp thông tin khung giờ bận cá nhân để tránh xếp trùng lịch học và tiếp nhận lịch học chính thức từ FocusFlow thông qua kết nối lịch hoặc tệp lịch chuẩn. |
| | Dịch vụ thư điện tử | Gửi liên kết đặt lại mật khẩu có thời hạn và gửi thư nhắc nhở định kỳ khi phát sinh nhiệm vụ quá hạn hoặc lộ trình gián đoạn dài ngày. |

---

## CHƯƠNG 2. PHẠM VI CHỨC NĂNG VÀ YÊU CẦU CHẤT LƯỢNG HỆ THỐNG

### 2.1. Phạm vi chức năng theo năm phân hệ nghiệp vụ

Để hiện thực hóa đồng bộ các chiến lược đặt mục tiêu, quản lý thời gian, tự giám sát và phản tư vốn được chứng minh có tác động tích cực trong môi trường học trực tuyến và kết hợp [2], [3], [4], phạm vi chức năng của FocusFlow được tổ chức thành năm phân hệ nghiệp vụ liên thông. Bên cạnh các chức năng nền tảng (nhóm năng lực cốt lõi), đề tài tích hợp chọn lọc các năng lực trí tuệ nâng cao giúp khép kín vòng lặp thích ứng cho người tự học. Tổng thể phạm vi chức năng được trình bày tại **Bảng 2.1**.

**Bảng 2.1.** Phạm vi chức năng theo năm phân hệ nghiệp vụ của FocusFlow

| Phân hệ nghiệp vụ | Nhóm năng lực cốt lõi | Nhóm năng lực nâng cao tích hợp |
| :--- | :--- | :--- |
| **1. Tài khoản, hồ sơ và hạn ngạch** | Đăng ký, đăng nhập (hỗ trợ đăng nhập bằng mật khẩu và tài khoản Google), quản lý phiên an toàn, tự đặt lại mật khẩu qua thư điện tử; thiết lập hồ sơ cá nhân, múi giờ và quỹ thời gian rảnh theo hai chế độ (hạn mức giờ theo ngày hoặc khung giờ cố định kèm mức năng lượng); kiểm soát hạn ngạch gọi AI hai pha; luồng nâng cấp gói trên môi trường thử nghiệm. | Lưu giữ bộ nhớ người học có cấu trúc xuyên suốt nhiều lộ trình (hồ sơ sở thích, nhịp học, điểm mạnh/yếu); hỗ trợ xuất dữ liệu cá nhân và yêu cầu xóa tài khoản tuân thủ nguyên tắc bảo vệ quyền riêng tư. |
| **2. Mục tiêu và lập kế hoạch lộ trình** | Làm rõ mục tiêu có ngữ cảnh bằng AI, phân rã lộ trình hai cấp (cột mốc và nhiệm vụ học tập) có kiểm tra quan hệ tiên quyết; lập lịch học tất định tách biệt khỏi cấu trúc lộ trình; hỗ trợ tạo và chỉnh sửa lộ trình thủ công khi không dùng AI; quản lý danh mục đa lộ trình và lưu trữ lộ trình đã dừng; cổng kiểm định lịch học ba tầng và cổng phê duyệt trước khi áp dụng lịch chính thức. | Nạp học liệu cá nhân (tài liệu văn bản, PDF, liên kết) phục vụ sinh lộ trình gắn trích dẫn nguồn (Hybrid RAG); dự báo tính khả thi mục tiêu; mô phỏng kịch bản thay đổi quỹ thời gian (*What-if Planning*) và thiết lập vùng đệm chống quá tải lịch. |
| **3. Thực thi phiên học và đồng bộ lịch** | Màn hình tiêu điểm học trong ngày (*Today Focus View*) và không gian thực thi phiên học (*Study Workspace*) gồm đồng hồ tập trung, danh sách đầu việc, bảng ghi nháp, ghi nhận kiến thức đọng lại (*Key Takeaway*) kèm mức tự tin; chế độ phiên học khả thi tối thiểu (*MVS* 10–15 phút); tự động lưu trạng thái khi gián đoạn kết nối; đồng bộ hai chiều có kiểm soát với lịch ngoài (nhập khung giờ bận, xuất lịch chính thức qua kết nối lịch, WebCal và tệp `.ics`). | Kiểm tra chất lượng đúc kết đầu ra phiên học và cơ chế nhắc hoàn tất ghi chú còn nợ sau khi khôi phục phiên học bị ngắt đột ngột; ghi nhận trạng thái học hằng ngày (*Daily Check-in*) làm đầu vào điều chỉnh tải học tập. |
| **4. Phân tích tiến độ và thích ứng** | Báo cáo định lượng tiến độ, thời lượng học thực tế và dòng thời gian bằng chứng học tập; phát hiện nhiệm vụ quá hạn định kỳ theo múi giờ cá nhân và gửi thư nhắc nhở mà không tự ý dời lịch ngầm; hỗ trợ tạm dừng, tiếp tục lộ trình kèm dời lịch tịnh tiến (*Domino Shift*); cơ chế phục hồi nhiệm vụ quá hạn có kiểm soát và giới hạn số lần dời lịch hằng tuần để hạn chế trì hoãn. | Chế độ kiểm chứng kiến thức cuối cột mốc (*Prove Mode*), phân loại nhóm lỗi sai thường gặp, gợi ý ôn tập ngắt quãng, theo dõi mức độ thành thạo khái niệm, nghi thức tổng kết – tự phản tư cuối tuần (*Weekly Reflection*) và nghi thức khởi động lại bốn bước cho lộ trình gián đoạn dài ngày. |
| **5. Quản trị vận hành tối giản** | Phân quyền truy cập riêng biệt cho quản trị viên; quản lý danh sách tài khoản, phân tầng gói và điều chỉnh hạn ngạch AI; đối soát lịch sử giao dịch thử nghiệm; theo dõi tình trạng vận hành chung của dịch vụ hệ thống và dịch vụ AI. | Theo dõi hạch toán chi phí và tần suất sử dụng AI ở mức tổng hợp nhằm phục vụ đánh giá hiệu quả vận hành mà không đọc nội dung học riêng tư của người học. |

### 2.2. Nguyên tắc vận hành cốt lõi và yêu cầu chất lượng hệ thống

Toàn bộ chức năng tại **Bảng 2.1** tuân thủ các quy tắc nghiệp vụ bất biến sau: (i) mọi đề xuất lịch học hoặc tái lập lịch do AI sinh ra đều ở trạng thái dự thảo và chỉ trở thành lịch chính thức khi có thao tác phê duyệt của người học; (ii) tác vụ nền không tự động dời ngày các nhiệm vụ quá hạn nhằm tránh làm sai lệch nhận thức tiến độ; (iii) thao tác dời lịch tịnh tiến khi người học chủ động tạm dừng lộ trình không bị tính là hành vi trì hoãn; (iv) mọi lịch học trước khi lưu đều phải vượt qua tầng kiểm định ràng buộc cứng về giới hạn thời lượng ngày, không chồng lấn khung giờ bận và bảo toàn thứ tự tiên quyết, chỉ cho phép tràn giờ nhẹ ở nhiệm vụ cuối khi có xác nhận tường minh; và (v) mọi lệnh gọi AI đều đi qua cơ chế giữ chỗ – hạch toán hạn ngạch nguyên tử và tự động hoàn trả khi dịch vụ gặp lỗi hoặc quá thời gian chờ [5], [6].

Về mặt kỹ thuật, hệ thống được triển khai theo kiến trúc ứng dụng web phân lớp mô-đun (FastAPI, PostgreSQL tích hợp tìm kiếm ngữ nghĩa, Redis cho hàng đợi tác vụ bất đồng bộ và giao diện Angular), bảo đảm dữ liệu giữa các phân hệ nghiệp vụ được cô lập rõ ràng và kết nối với dịch vụ AI thông qua tầng điều phối trung gian có kiểm soát. Các yêu cầu phi chức năng định lượng trọng yếu mà hệ thống phải đáp ứng được tổng hợp tại **Bảng 2.2**.

**Bảng 2.2.** Các yêu cầu phi chức năng định lượng trọng yếu của hệ thống

| Nhóm chất lượng | Yêu cầu định lượng mục tiêu | Ý nghĩa đối với phạm vi thực hiện |
| :--- | :--- | :--- |
| **Hiệu năng phản hồi** | Thời gian khởi tạo đề xuất lộ trình AI `≤ 60 giây` (ngưỡng ngắt chờ cứng `60 giây`, mục tiêu phân vị 95 `≤ 60 giây`); phản hồi giao diện cho thao tác thường nhật `≤ 500 ms` và API xử lý `≤ 200 ms` ở tải đồng thời tối thiểu `20` người dùng. | Bảo đảm trải nghiệm liền mạch, không gây gián đoạn tập trung khi người học lập kế hoạch và thực thi phiên học. |
| **Bảo mật và quyền riêng tư** | Mật khẩu lưu dưới dạng băm an toàn; phiên xác thực lưu trong cookie bảo vệ chống truy cập từ kịch bản phía trình duyệt; mọi tài nguyên kiểm tra quyền sở hữu theo từng người dùng; mã hóa thông tin kết nối lịch ngoài; cô lập dữ liệu học liệu nạp từ người dùng để phòng chống chèn lệnh độc hại và truy cập trái phép vào mạng nội bộ; không lộ khóa bí mật trong mã nguồn. | Bảo vệ an toàn dữ liệu học tập cá nhân, tài khoản và khóa dịch vụ khi triển khai trên môi trường công khai. |
| **Độ sẵn sàng và phục hồi** | Mức độ sẵn sàng dịch vụ `≥ 95%` trên môi trường thử nghiệm công khai trong suốt giai đoạn đánh giá người dùng; có cơ chế kiểm tra sức khỏe dịch vụ, sao lưu dữ liệu và tự động lưu trạng thái phiên học khi mất kết nối quá `5 phút`. | Giảm thiểu rủi ro mất dữ liệu học tập và bảo đảm hệ thống vận hành ổn định trong quá trình thử nghiệm thực tế. |
| **Tương thích và khả năng tiếp cận** | Giao diện hiển thị nhất quán, không vỡ bố cục trên màn hình máy tính (`≥ 1024 px`) và thiết bị di động (`375–768 px`), hỗ trợ chế độ sáng/tối; điểm đánh giá khả năng tiếp cận (Lighthouse Accessibility) đạt `≥ 90/100`. | Đáp ứng thói quen truy cập linh hoạt của người tự học trên nhiều thiết bị mà không cần cài đặt ứng dụng di động riêng. |
| **Độ tin cậy và kiểm soát AI** | `100%` đầu ra lập kế hoạch và đánh giá từ AI tuân thủ cấu trúc dữ liệu quy định trước khi đi qua cổng kiểm định; có cơ chế ngắt mạch tự động khi dịch vụ AI lỗi liên tiếp và chuyển mượt sang chế độ lập lịch thủ công; chi phí trung bình mỗi lần sinh lộ trình tối đa 6 cột mốc được kiểm soát `≤ 0,30 USD` (và `≤ 0,05 USD`/cột mốc với lộ trình dài). | Ngăn chặn dữ liệu sai cấu trúc làm lỗi hệ thống, kiểm soát chi phí vận hành và duy trì khả năng sử dụng liên tục khi dịch vụ ngoài gián đoạn [5]. |

---

## CHƯƠNG 3. GIỚI HẠN PHẠM VI, SẢN PHẨM ĐẦU RA VÀ TIÊU CHÍ NGHIỆM THU

### 3.1. Phân định nội dung ngoài phạm vi thực hiện

Để bảo đảm chiều sâu chất lượng cho bài toán tự điều chỉnh học tập cá nhân và tính khả thi trong khuôn khổ thời gian thực hiện đồ án, đề tài chủ động loại trừ một số tính năng mở rộng khỏi phạm vi hiện tại. Việc phân định minh bạch giữa phần thực hiện và phần không thực hiện giúp tránh hiện tượng phình to phạm vi và giữ sự nhất quán với mục tiêu đã đăng ký [6]. Danh mục các hạng mục nằm ngoài phạm vi được trình bày tại **Bảng 3.1**.

**Bảng 3.1.** Phân định các hạng mục ngoài phạm vi thực hiện của đề tài

| STT | Hạng mục ngoài phạm vi | Lý do loại trừ và định hướng thay thế trong hiện tại |
| :---: | :--- | :--- |
| 1 | **Ứng dụng di động gốc (iOS / Android)** | Tập trung hoàn thiện trải nghiệm ứng dụng web tương thích đa thiết bị trên trình duyệt máy tính và điện thoại di động. |
| 2 | **Mạng xã hội, cộng đồng và học nhóm thời gian thực** | FocusFlow hướng tới công cụ tự học cá nhân chuyên sâu nhằm giảm thiểu xao nhãng; không xây dựng tính năng kết bạn, trò chuyện, bảng tin hay phòng học nhóm. |
| 3 | **Chợ lộ trình và kho mẫu chia sẻ công khai** | Không triển khai sàn trao đổi hoặc chia sẻ công khai lộ trình giữa nhiều người dùng trong giai đoạn hiện tại. |
| 4 | **Nền tảng LMS đầy đủ và lưu trữ video bài giảng** | Hệ thống không thay thế nền tảng khóa học hay giảng viên chuyên môn; không lưu trữ/phát video bài giảng, không tổ chức nộp bài và chấm điểm cấp chứng chỉ học thuật. |
| 5 | **Tích hợp thiết bị đeo sinh trắc học** | Không thu thập nhịp tim hoặc dữ liệu giấc ngủ từ đồng hồ thông minh; thay bằng khai báo mức năng lượng và phản hồi hằng ngày của người học. |
| 6 | **Chỉnh sửa cấu trúc lộ trình từ ứng dụng lịch bên ngoài** | Lịch ngoài chỉ đóng vai trò nguồn tham chiếu giờ bận và nơi hiển thị lịch học chính thức, không ghi đè ngược cấu trúc lộ trình trong FocusFlow. |
| 7 | **Thanh toán tiền thật thương mại và hoàn tiền đa tiền tệ** | Luồng nâng cấp gói chỉ tích hợp và kiểm chứng trên môi trường cổng thanh toán thử nghiệm (sandbox) nhằm tránh ràng buộc pháp lý kinh doanh. |
| 8 | **Hệ thống quản trị nội dung và đa tổ chức phức tạp** | Cổng quản trị chỉ dừng ở mức vận hành tối giản (tài khoản, hạn ngạch, đối soát giao dịch thử nghiệm, giám sát hệ thống); không xây dựng hệ thống biên tập học liệu hay đa phân vùng doanh nghiệp. |
| 9 | **Các hướng nghiên cứu trí tuệ giai đoạn tiếp theo** | Không cam kết trong phạm vi hiện tại đối với: tối ưu hóa đa mục tiêu theo trọng số động nâng cao, trợ lý huấn luyện chủ động tự kích hoạt, tự biến đổi chiến lược sư phạm, tự động tìm kiếm học liệu mở trên web, đánh giá năng lực thích ứng theo lý thuyết trắc nghiệm hiện đại (IRT) và dự báo kiệt sức dài hạn. |

### 3.2. Giả định vận hành và giới hạn học thuật

Phạm vi triển khai của đề tài dựa trên hai giả định kỹ thuật cơ bản: người học có kết nối Internet ổn định khi sử dụng các chức năng suy luận AI trực tuyến và đồng bộ lịch ngoài; đồng thời nhà cung cấp mô hình ngôn ngữ lớn hỗ trợ trả về dữ liệu có cấu trúc ổn định. Bên cạnh đó, hệ thống duy trì cấu hình mô phỏng ngoại tuyến có kiểm soát phục vụ kiểm thử tự động và bảo đảm khả năng trình diễn trong điều kiện mạng không ổn định.

Về giới hạn học thuật và đạo đức nghiên cứu, đề tài khẳng định nhất quán với báo cáo *Mục tiêu của đề tài*: FocusFlow không thay thế hoạt động giảng dạy, cố vấn hay đánh giá chuyên môn của giảng viên; AI không tự quyết định thay đổi lịch học chính thức của người học [5]. Phạm vi đánh giá thực nghiệm chỉ đo lường tính khả dụng, hiệu quả thực thi ngắn hạn và mức độ hài lòng của người dùng trong thời gian thực hiện đồ án; đề tài không đưa ra kết luận về tác động học tập dài hạn và không suy luận năng lực người học chỉ dựa trên một chỉ số đơn lẻ. Mọi ngưỡng chỉ số hiệu quả được nêu trong hồ sơ đều là mục tiêu nghiệm thu và chỉ được kết luận sau khi thu thập dữ liệu kiểm thử hợp lệ.

### 3.3. Sản phẩm đầu ra và phương thức nghiệm thu

Sản phẩm bàn giao cuối cùng của đề tài bao gồm bốn nhóm cấu phần chính: ứng dụng web triển khai ổn định trên môi trường thử nghiệm công khai; mã nguồn, cơ sở dữ liệu và quy trình tích hợp – kiểm thử tự động; bộ tài liệu phân tích yêu cầu, thiết kế hệ thống và hồ sơ kỹ thuật khớp với mã nguồn; và báo cáo đánh giá thực nghiệm với người dùng mục tiêu. Các sản phẩm đầu ra cùng tiêu chí nghiệm thu tổng quát được tổng hợp tại **Bảng 3.2**.

**Bảng 3.2.** Danh mục sản phẩm đầu ra và tiêu chí nghiệm thu tổng quát

| Nhóm sản phẩm đầu ra | Thành phần bàn giao chính | Tiêu chí nghiệm thu tổng quát |
| :--- | :--- | :--- |
| **Ứng dụng web triển khai công khai** | Phiên bản web FocusFlow chạy trên môi trường thử nghiệm công khai có giao thức bảo mật, kèm cấu hình đóng gói khởi chạy đồng bộ. | Đáp ứng đầy đủ năm phân hệ chức năng trong phạm vi; vận hành ổn định không phát sinh lỗi nghiêm trọng khi trình diễn các luồng nghiệp vụ cốt lõi; giao diện tương thích đa thiết bị và đạt chuẩn tiếp cận. |
| **Mã nguồn và cơ sở dữ liệu** | Kho mã nguồn backend, frontend có lịch sử phát triển liên tục, lược đồ cơ sở dữ liệu chuẩn hóa và quy trình tích hợp – kiểm thử – triển khai tự động (CI/CD). | Cấu trúc mô-đun rõ ràng, không lộ khóa bí mật; đạt kiểm thử tự động đa tầng (đơn vị, tích hợp, giao diện API và đầu cuối) với độ phủ mô-đun cốt lõi đạt ngưỡng cao và không còn lỗi nghiêm trọng tồn đọng. |
| **Tài liệu kỹ thuật và báo cáo học thuật** | Đặc tả yêu cầu, mô hình thiết kế hệ thống (kiến trúc, cơ sở dữ liệu, biểu đồ hành vi/lớp), nhật ký kiểm soát việc sử dụng AI trong phát triển và báo cáo tiểu luận hoàn chỉnh. | Nội dung phân tích – thiết kế thống nhất với mã nguồn thực tế; trình bày đúng chuẩn học thuật, trích dẫn nguồn ngoại ngữ đáng tin cậy và bảo đảm yêu cầu liêm chính học thuật [6]. |
| **Hồ sơ thực nghiệm người dùng (UAT)** | Kịch bản tác vụ thực nghiệm, dữ liệu đo lường ẩn danh, bảng khảo sát thang đo SUS và kết quả ít nhất một vòng cải tiến dựa trên phản hồi. | Thực nghiệm trên tối thiểu `10` người dùng thực thuộc nhóm mục tiêu; kiểm chứng bộ năm chỉ số KPI đã xác lập ở báo cáo Mục tiêu gồm thời gian khởi tạo lộ trình `≤ 5 phút`, hiệu quả thực thi buổi học `≥ 80%`, tỷ lệ nhiệm vụ được xếp lịch `≥ 95%`, tỷ lệ hoàn thành tác vụ UAT `≥ 90%` và điểm SUS trung bình `≥ 80/100` [7]. |

---

## PHẦN KẾT LUẬN

Báo cáo đã làm rõ phạm vi thực hiện của đề tài **FocusFlow** trên cơ sở mở rộng trực tiếp từ các mục tiêu và chỉ số đo lường đã đề ra. Trọng tâm của phạm vi là xây dựng một hệ thống web thống nhất năm phân hệ nghiệp vụ xoay quanh ba thực thể độc lập (*Roadmap*, *Schedule*, *Learner Model*), kết hợp hài hòa giữa suy luận ngữ nghĩa của AI, lập lịch tất định và quyền phê duyệt của người học đối với mọi thay đổi trên lịch học chính thức.

Bên cạnh việc xác định rõ các chức năng triển khai và yêu cầu phi chức năng định lượng về hiệu năng, bảo mật, độ sẵn sàng, khả năng tiếp cận và kiểm soát AI, báo cáo cũng phân định rạch ròi các hạng mục nằm ngoài phạm vi cùng những giới hạn học thuật cần tôn trọng. Ranh giới này giúp nhóm tập trung nguồn lực vào bài toán cốt lõi, bảo đảm tính khả thi và tính nhất quán từ thiết kế đến triển khai.

Toàn bộ danh mục sản phẩm đầu ra và tiêu chí nghiệm thu trong báo cáo là cơ sở để định hướng quá trình hoàn thiện hệ thống, tổ chức kiểm thử kỹ thuật và thực hiện đánh giá UAT với người dùng thực. Kết quả đo lường định lượng cùng phản hồi thực nghiệm sẽ là căn cứ khách quan để xác nhận mức độ hoàn thành mục tiêu đề tài và đề xuất các hướng mở rộng phù hợp trong giai đoạn tiếp theo.

---

## TÀI LIỆU THAM KHẢO

[1] Zimmerman, B. J. (2002). Becoming a Self-Regulated Learner: An Overview. *Theory Into Practice*, 41(2), 64–70. https://doi.org/10.1207/S15430421TIP4102_2  
[2] UNESCO. (2023). *Global Education Monitoring Report 2023: Technology in education: A tool on whose terms?* https://unesdoc.unesco.org/ark:/48223/pf0000385723  
[3] Faza, A., & Lestari, I. A. (2025). Self-Regulated Learning in the Digital Age: A Systematic Review of Strategies, Technologies, Benefits, and Challenges. *International Review of Research in Open and Distributed Learning*, 26(2), 25–58. ERIC EJ1477329.  
[4] Guntur, M., & Purnomo, Y. W. (2024). A Meta-Analysis of Self-Regulated Learning Interventions Studies on Learning Outcomes in Online and Blended Environments. *Online Learning*, 28(3), 563–584. https://doi.org/10.24059/olj.v28i3.4025  
[5] National Institute of Standards and Technology. (2023). *Artificial Intelligence Risk Management Framework (AI RMF 1.0)*. NIST AI 100-1. https://doi.org/10.6028/NIST.AI.100-1  
[6] ISO/IEC/IEEE. (2018). *ISO/IEC/IEEE 29148:2018 Systems and software engineering — Life cycle processes — Requirements engineering*. https://www.iso.org/standard/72089.html  
[7] Brooke, J. (1996). SUS: A quick and dirty usability scale. In P. W. Jordan et al. (Eds.), *Usability Evaluation in Industry* (pp. 189–194). Taylor & Francis.
