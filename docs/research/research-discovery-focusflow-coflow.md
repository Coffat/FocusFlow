# Tổng hợp Research Discovery FocusFlow và CofFlow

## Mục đích và phạm vi

Tài liệu này lưu lại cuộc vấn đáp định hướng nâng cấp FocusFlow thành đồ án tốt nghiệp và đề tài nghiên cứu khoa học. Nội dung được tổng hợp từ cuộc trò chuyện **Nâng cấp dự án thành đồ án NCKH**. Đây là nhật ký khám phá và bản đồ giả thuyết, không phải SRS, ADR, thiết kế kỹ thuật đã chốt hay tuyên bố về tính mới khoa học.

FocusFlow và CofFlow là hai hướng nghiên cứu song song: FocusFlow chuyên sâu về học tập và phát triển kỹ năng; CofFlow tìm hiểu lập kế hoạch đa lĩnh vực. Chưa quyết định CofFlow chỉ là testbed, phần mở rộng hay phải dùng chung engine với FocusFlow.

## Kết luận tạm thời

Vấn đề trung tâm không phải là sinh một roadmap ban đầu bằng LLM, mà là duy trì và phát triển một kế hoạch phù hợp khi trạng thái người dùng, mục tiêu, nguồn lực và thế giới thực liên tục thay đổi. Hướng nghiên cứu có triển vọng là một **planning engine thích nghi, có kiểm chứng, có khả năng học hỏi và kế thừa giá trị từ lịch sử**. Chưa có đủ bằng chứng để chốt kiến trúc, mô hình ba pha, phạm vi đa lĩnh vực, hay một đóng góp khoa học cụ thể.

## 1. Bối cảnh ban đầu

FocusFlow đã có nền tảng cho một AI-powered study planner: roadmap, task, lịch học, theo dõi tiến độ, mô hình người học, AI harness, kiểm định đầu ra và lập lịch tất định. Giá trị NCKH không thể chỉ dựa vào việc có LLM, RAG, multi-agent, memory hay tự động lập lịch, vì các kỹ thuật này đã xuất hiện rộng rãi.

Định hướng nâng cấp được hình dung theo bốn nấc:

1. Ứng dụng: AI tạo kế hoạch học tập.
2. Engineering: hệ thống thích nghi với năng lực, hành vi và thời gian thực tế.
3. Research: closed-loop adaptive learning optimization được mô hình hóa và đánh giá thực nghiệm.
4. Product: personal learning operating system hỗ trợ phát triển năng lực dài hạn.

## 2. Quan điểm của người dùng

### 2.1 Triết lý về chất lượng kế hoạch

- Không có kế hoạch hoàn hảo vĩnh viễn; chỉ có kế hoạch phù hợp nhất với bối cảnh hiện tại.
- Roadmap luôn mô tả tương lai nên biến cố là bình thường, không phải ngoại lệ.
- Hai năng lực cần được ưu tiên là **thích nghi** và **học hỏi**.
- Tầm nhìn cần đủ xa, nhưng mức chi tiết phải giới hạn bởi thông tin đáng tin cậy. Mọi kế hoạch xa đều chứa giả thuyết; có bằng chứng phản bác thì phải điều chỉnh.

### 2.2 Kế thừa khi tái tạo roadmap

- Thay đổi năng lực, thời gian, lịch thi, chuyến đi, mốc sản phẩm hoặc mục tiêu phải có thể làm lộ trình thay đổi.
- Không nên xóa và sinh lại từ đầu một cách mù quáng. Cần **tái tạo có cấu trúc**: giữ lại những gì đã đạt được, nhận diện chính xác thay đổi, so sánh với lộ trình cũ và tái sử dụng phần còn giá trị.
- Dữ liệu về hành vi, sở thích, thói quen, thành công, thất bại cùng các yếu tố chủ quan và khách quan đều là dữ liệu có giá trị để cải thiện lộ trình sau.

### 2.3 Học hỏi và khám phá

- AI cần vừa hiểu từng người dùng, vừa học từ trải nghiệm cộng đồng, vừa cải thiện chính phương pháp lập kế hoạch.
- Phản hồi cộng đồng phải được hiểu theo bản chất: khẩu vị và ngân sách là tương đối; rủi ro vệ sinh có thể cần xử lý mạnh hơn.
- Nên chủ động dành một phần cơ hội cho các phương án mới và chấp nhận đánh đổi ngắn hạn để tăng chất lượng dài hạn.
- Người dùng có thể chọn giữa nhiều phương án/chiến lược, nhưng sự lựa chọn cần đi kèm việc quan sát kết quả thực tế.

### 2.4 Quan điểm về trí nhớ và quên

- Quên có chiến lược có thể giúp nhớ tốt hơn: giảm nhiễu, khuyến khích retrieval practice, giảm ảo giác hiểu biết và hỗ trợ khái quát hóa.
- Học lại không phải làm lại từ số không; kinh nghiệm cũ là nền cho tri thức được cập nhật.

### 2.5 Mở rộng phạm vi

- Không mặc định bị giới hạn vào AI harness, mô hình ba pha hay roadmap học tập hiện có.
- Có thể nghiên cứu một engine sinh lộ trình cho nhiều bối cảnh: học tập, nghề nghiệp, dự án, tài chính, sức khỏe, du lịch, sự kiện và product roadmap.

## 3. Phản biện và làm rõ trong vấn đáp

### 3.1 Harness và mô hình ba pha

- AI Harness là hạ tầng quản lý model, context, memory, tool, retry và observability; không tự động là đóng góp khoa học.
- Planning Engine là ứng viên cho đối tượng nghiên cứu: biểu diễn bài toán, phân rã mục tiêu, chọn phương pháp, kiểm tra ràng buộc, lập lịch và thích nghi.
- Pipeline ba pha sinh kế hoạch → kiểm định → sửa chữa là giả thuyết kiến trúc, không phải chân lý. Phải so sánh với baseline và tách đóng góp của từng cơ chế bằng thực nghiệm.
- Một JSON output chung không đồng nghĩa một trí tuệ lập kế hoạch chung. Các bài toán học, du lịch, dự án và tài chính có ràng buộc, hàm mục tiêu và mức rủi ro khác nhau.

### 3.2 Chất lượng, tính phù hợp và tính khả thi

- Độ chi tiết không đồng nghĩa độ tin cậy. Kế hoạch chi tiết nhưng thiếu bằng chứng tạo ra “chính xác giả”.
- Độ chi tiết nên phụ thuộc vào: mức hiểu biết, bất định, hậu quả, chi phí thay đổi, thời gian chờ, độ cấp thiết và phụ thuộc với quyết định khác; không chỉ phụ thuộc vào khoảng cách thời gian.
- Một số quyết định xa cần chi tiết sớm, ví dụ kỳ thi, vé di chuyển hoặc kiến trúc dài hạn.
- Cần tách trạng thái kế hoạch khỏi trạng thái thế giới thực: có thể version roadmap, nhưng không thể rollback kiến thức, thời gian, tiền hoặc hành động đã xảy ra.

### 3.3 Tái tạo có cấu trúc

- Các giá trị cần đánh giá để kế thừa: achievement, knowledge, artifact, experience và commitment.
- Completion không đồng nghĩa current validity hay transferability. Một task đã hoàn thành có thể đã lỗi thời hoặc vẫn hữu ích cho mục tiêu khác.
- Tái sử dụng là phương tiện, không phải mục tiêu. Tối đa hóa tỷ lệ tái sử dụng có thể tạo sunk-cost fallacy; đôi khi phải tái tạo phần lớn roadmap.
- Lịch sử cần được giữ theo cách cho phép đánh giá lại, thay vì được coi là chân lý mặc định.

### 3.4 Trí nhớ, quên và tri thức có điều kiện

- Không nên gọi mọi hành động là “quên”. Cần phân biệt decay, suppression, consolidation, invalidation, replacement và deletion.
- Với dữ liệu đã lỗi thời, hệ thống có thể ngừng dùng nó như sự thật hiện tại nhưng còn giữ lịch sử khi có mục đích hợp lệ và người dùng cho phép.
- Nén sự kiện thô thành mẫu hành vi và tri thức có điều kiện làm giảm nhiễu/context, nhưng nén sai có thể làm mất bằng chứng để sửa nhận thức.
- Mỗi loại tri thức có tốc độ lỗi thời riêng. Trạng thái tức thời, thuộc tính môi trường, sở thích, năng lực, tri thức ổn định và cảnh báo an toàn không nên dùng cùng một quy luật suy giảm.
- Không được giữ bản sao bí mật của dữ liệu người dùng yêu cầu xóa dưới danh nghĩa memory tiềm ẩn.

### 3.5 Học cá nhân, cộng đồng và planner

| Cấp độ | Câu hỏi trọng tâm |
| --- | --- |
| Personal learning | Hệ thống hiểu người dùng này đến mức nào? |
| Collective learning | Hệ thống hiểu phương án và thế giới thực đến mức nào? |
| Planner learning | Chiến lược lập kế hoạch của hệ thống hiệu quả đến mức nào? |

- Dữ liệu cộng đồng không được gộp vội thành điểm trung bình. Cần xét nguồn gốc, độ tin cậy, tính độc lập, thời điểm, điều kiện áp dụng và tác động nếu sai.
- Không auto-blacklist một đối tượng toàn cục chỉ từ một phản hồi chưa xác minh. Có thể ghi nhận, tiếp tục xác minh, hạn chế đề xuất hoặc loại khỏi đề xuất tùy mức bằng chứng và rủi ro.
- Preference feedback cho biết người dùng thích gì; outcome feedback cho biết điều gì có hiệu quả. Cả hai cần thiết nhưng không thay thế nhau.

### 3.6 Khám phá và an toàn

- Khai thác kinh nghiệm cũ giúp ổn định, khám phá giúp tìm phương án tốt hơn; cần một chính sách cân bằng thay vì tỷ lệ khám phá cố định.
- Khám phá có thể ở cấp thành phần của roadmap để khoanh vùng rủi ro, nhưng có thể bỏ lỡ các chiến lược chỉ hiệu quả khi áp dụng đồng bộ.
- Mức khám phá nên phụ thuộc vào rủi ro, khả năng khôi phục, chi phí thất bại, mức cấp thiết, tri thức hiện có, giá trị thông tin kỳ vọng và mức sẵn sàng thử nghiệm của người dùng.
- Không được đánh đổi an toàn, tài sản hoặc cơ hội khó khôi phục chỉ để thu thập dữ liệu.

## 4. Những điểm đã thống nhất tạm thời

1. Roadmap là một giả thuyết vận hành có điều kiện, không phải bản cam kết bất biến về tương lai.
2. Mục tiêu tối ưu là sự phù hợp theo bối cảnh, không phải một chỉ số “chất lượng hoàn hảo” bất biến.
3. Hệ thống cần vòng lặp closed-loop: quan sát → đánh giá → điều chỉnh → thực hiện → học từ kết quả.
4. Điều chỉnh cần có kế thừa, truy vết nguyên nhân và đánh giá lại giá trị lịch sử.
5. Memory nên là tri thức có điều kiện, có nguồn gốc, độ tin cậy, thời hạn/điều kiện hiệu lực; không chỉ là danh sách facts.
6. LLM nên được dùng cùng các kiểm tra và tối ưu hóa tất định cho những ràng buộc cứng; không mặc định là bộ phận duy nhất giải toàn bộ planning problem.
7. Tiếp tục phản biện hai hướng FocusFlow và CofFlow song song; quan hệ kiến trúc giữa chúng chưa được quyết định.
8. Mọi tuyên bố về hiệu quả hoặc tính mới phải được kiểm chứng bằng literature review và thí nghiệm đối chứng.

## 5. Giả thuyết nghiên cứu đang mở

### Các nội dung bổ sung từ những lượt vấn đáp tiếp theo

- Người dùng chọn lấy **quá trình tích lũy và phát triển giá trị của người dùng làm trung tâm**; roadmap là công cụ hữu ích. Thất bại đạt mục tiêu vẫn có thể tạo ra kỹ năng, kinh nghiệm hoặc sản phẩm có giá trị.
- Người dùng muốn AI chủ động phát hiện và chỉ ra tiềm năng, cơ hội và mục tiêu chưa được nhận ra. Cần phân biệt phát hiện, đánh giá và thuyết phục; quyền lựa chọn thuộc người dùng.
- Cần cân bằng thành tựu trước mắt với năng lực mở ra cơ hội tương lai. Ví dụ, sát kỳ thi có thể cần ưu tiên ôn thi; cách phân bổ theo giai đoạn và các loại immediate, long-term, option, protective và compounding value là khung đề xuất, chưa được kiểm chứng.
- Người dùng cho rằng nên dựa vào tri thức tích lũy cá nhân và cộng đồng, không sinh mới hoàn toàn khi không có yếu tố đặc biệt. Phản biện: phải phân tích trước khi xác định có yếu tố đặc biệt; tái sử dụng tri thức, tài nguyên, thành phần, chiến lược, kinh nghiệm, suy luận và cả plan là các mức khác nhau.
- Người dùng muốn AI hiểu toàn diện và chủ động suy luận; với trở ngại, cần phân tích bản chất: thích nghi với giới hạn thời gian, đồng thời hỗ trợ người dùng vượt qua trì hoãn khi phù hợp. Không mặc định mọi hành vi quan sát được là đặc điểm cố định.
- Người dùng cho rằng dùng công cụ không tự động làm mất kỹ năng và người dùng có thể học trong quá trình sử dụng. Phản biện: sử dụng công cụ không tự đảm bảo học được; cần đánh giá khả năng tự lập kế hoạch, kiểm soát và mức phụ thuộc thực tế.
- Hành động lệch kế hoạch nên được xem trước hết là thử nghiệm cần quan sát; chỉ coi là vấn đề khi có bằng chứng gây hại cho kết quả người dùng mong muốn. Không đồng nhất tuân thủ với năng lực hoặc thành công.
- Goal discovery cần phân biệt mục tiêu thực sự, deadline và ràng buộc; cần xem xét Goodhart và sự khác biệt giữa chỉ số đo với giá trị người dùng thực sự theo đuổi.

Các lượt đối thoại đầy đủ trong giới hạn truy xuất được lưu tại [phụ lục hội thoại](research-discovery-phu-luc-hoi-thoai.md), bao gồm ví dụ và phản biện chi tiết.

| Mã | Giả thuyết | Trạng thái |
| --- | --- | --- |
| H1 | Tái tạo roadmap có cấu trúc giúp duy trì hiệu quả trong khi giảm xáo trộn và chi phí so với sinh lại toàn bộ. | Chưa kiểm chứng |
| H2 | Tri thức có điều kiện, có provenance và hiệu lực theo thời gian giúp thích nghi tốt hơn memory fact-only. | Chưa kiểm chứng |
| H3 | Chính sách chọn độ chi tiết theo bất định, hậu quả và phụ thuộc tốt hơn horizon cố định theo thời gian. | Chưa kiểm chứng |
| H4 | Tách personal, collective và planner learning cải thiện chất lượng học hỏi và an toàn so với một memory chung. | Chưa kiểm chứng |
| H5 | Khám phá có kiểm soát theo rủi ro và khả năng khôi phục tốt hơn khai thác thuần túy hoặc khám phá ngẫu nhiên. | Chưa kiểm chứng |
| H6 | Lõi planning thích nghi có thể khái quát qua FocusFlow và CofFlow với domain adapters, trong khi ràng buộc domain vẫn do deterministic validators xử lý. | Chưa kiểm chứng |
| H7 | Hành vi lệch khỏi kế hoạch của người dùng có thể là natural experiment hữu ích, không chỉ là lỗi tuân thủ. | Chưa kiểm chứng |

## 6. Câu hỏi chưa trả lời

### Phạm vi và đóng góp

- Nên tập trung một bài toán học tập đủ sâu hay chứng minh engine đa lĩnh vực?
- Đâu là khoảng trống rõ ràng so với adaptive planning, plan repair, continual learning, personalization, contextual bandits và LLM planning?
- Đóng góp sẽ là mô hình biểu diễn, thuật toán, policy, benchmark, dataset, giao thức đánh giá hay tổ hợp có thể tách đo được?

### Mô hình và quyết định

- Đơn vị trung tâm là roadmap, goal hay user assets/learner model xuyên nhiều roadmap?
- Khi nào hệ thống sửa cục bộ, tái tối ưu schedule, tái tạo roadmap có cấu trúc, hay yêu cầu người dùng làm rõ/đổi goal?
- AI nên hỗ trợ goal discovery/refinement đến đâu, và khi nào chỉ thực hiện goal đã cho?
- Làm thế nào để định lượng plan stability, xáo trộn, tính khả thi, chất lượng đầu ra và hiệu quả dài hạn?

### Tri thức và dữ liệu

- Schema tối thiểu cho conditional knowledge là gì: claim, evidence, scope, confidence, freshness, provenance, validity condition và action policy có đủ không?
- Cách giữ evidence thô bao lâu để có thể audit/sửa tri thức nén mà vẫn tôn trọng quyền riêng tư và quyền xóa?
- Làm sao phát hiện causal confounding, data poisoning và feedback loop khi học từ cộng đồng?

### Khám phá và đạo đức

- Ai chịu chi phí thử nghiệm? Cần consent, opt-out, safety floor và rollback như thế nào?
- Loại quyết định nào bị cấm hoặc bị giới hạn khám phá, đặc biệt với tài chính và sức khỏe?
- Khi cộng đồng phản hồi trái với sở thích cá nhân, cách ưu tiên evidence nào?

### Thực nghiệm

- Baseline nào phù hợp: LLM one-shot, fixed three-phase, full regeneration, deterministic optimizer, hay human-crafted plan?
- Có thể thu thập dữ liệu thực tế đủ dài không; nếu chưa, simulator hoặc benchmark cần được thiết kế và kiểm định thế nào?
- Outcome nào đo đúng hơn completion rate: mastery, retention, time-to-goal, plan stability, satisfaction, cognitive load, cost hay safety incidents?

## 7. Hướng đi thực dụng đề xuất

1. Có thể cân nhắc FocusFlow làm case study đầu tiên để kiểm soát phạm vi; đây là đề xuất, chưa phải lựa chọn của người dùng.
2. Viết literature review có hệ thống trước khi chốt novelty; truy nguyên và kiểm tra trực tiếp mọi bài báo/benchmark đã được nhắc đến trong vấn đáp.
3. Chọn một giả thuyết chính có thể đo được, ưu tiên H1 hoặc H2, rồi xác định 2–3 baseline rõ ràng.
4. Thiết kế event log và evaluation protocol trước khi mở rộng tính năng; bảo đảm có dữ liệu để so sánh trước/sau điều chỉnh.
5. Tiếp tục khảo sát CofFlow độc lập, kể cả khả năng xây dựng engine riêng; chưa đặt điều kiện phải chứng minh lõi FocusFlow trước.
6. Không sửa SRS, ADR hoặc mô hình dữ liệu hiện hành chỉ dựa trên tài liệu khám phá này; mọi thay đổi cần qua quy trình spec và kiểm tra xung đột.

## 8. Lưu ý về bằng chứng

Cuộc vấn đáp đã nhắc tới các hướng như plan repair, stable planning, retrieval practice, desirable difficulties, selective forgetting, continual learning, safe exploration, contextual bandits, LLM verification và benchmark planning. Các tham chiếu trong cuộc hội thoại là manh mối để truy tìm, **không phải thư mục tài liệu đã được thẩm định**. Trước khi dùng trong đề cương, báo cáo, luận văn hoặc tuyên bố novelty, cần kiểm tra bản gốc, năm công bố, venue, phạm vi kết quả và giới hạn của từng nguồn.

## 9. Nguyên tắc dẫn đường cho các phiên vấn đáp tiếp theo

> Không tối ưu một kế hoạch tĩnh. Tối ưu khả năng cùng người dùng xây dựng, kiểm chứng, điều chỉnh và học hỏi từ kế hoạch qua thời gian — trong giới hạn an toàn, bằng chứng và quyền kiểm soát của người dùng.

## 10. Bổ sung hồ sơ vấn đáp — checkpoint 01–22

### 10.1. Ghi chú về nguồn và cách đọc

Không tìm thấy tệp có tên chính xác `FocusFlow_CofFlow_Research_Discovery.md` trong workspace hay Library/Work. Bản này là tài liệu gốc tương đương, còn [phụ lục hội thoại](research-discovery-phu-luc-hoi-thoai.md) lưu bản ghi có thể truy vết của cuộc trò chuyện **Nâng cấp dự án thành đồ án NCKH**. Phần bổ sung này không xóa hay thay thế nội dung phía trên.

- **[U] Phát biểu người dùng:** ưu tiên về hướng khám phá hoặc giá trị mong muốn, không phải kết luận khoa học.
- **[M] Phản biện/đề xuất mentor:** khung phân tích do trợ lý nêu ra để tiếp tục kiểm tra, không phải quyết định đã chốt.
- **[H] Giả thuyết:** mệnh đề có thể kiểm tra; mọi giả thuyết dưới đây chưa được xác nhận qua literature review hay thí nghiệm.
- **[E?] Evidence chưa xác minh:** nguồn, tên bài, ví dụ hoặc tuyên bố xuất hiện trong hội thoại/phụ lục; chưa được kiểm tra trực tiếp bản gốc, venue, phạm vi và khả năng tái lập.

Số checkpoint dưới đây là chỉ mục chuẩn hóa để tiếp nối nghiên cứu. Với nội dung nguyên văn, xem phụ lục thay vì suy diễn chi tiết từ bản tóm tắt.

| CP | Trọng tâm | Phát biểu/đồng thuận tạm thời | Phản biện hoặc giả thuyết còn mở | Trạng thái |
| --- | --- | --- | --- | --- |
| 01 | Phạm vi khám phá | [U] Giữ song song FocusFlow (học tập/kỹ năng) và CofFlow (đa lĩnh vực); chưa chốt đề tài. | [M] Cùng tên “roadmap” không chứng minh cùng bài toán planning. | Mở |
| 02 | Bản chất kế hoạch | [U] Kế hoạch phải thay đổi theo bối cảnh. | [H] Plan là giả thuyết vận hành có điều kiện, không phải cam kết bất biến. | Mở |
| 03 | Học từ trải nghiệm | [U] AI học từ cá nhân lẫn cộng đồng. | [M] Tách personal, collective và planner learning để tránh gộp mù quáng. | Mở |
| 04 | Khám phá–khai thác | [U] Cần có cơ hội cho phương án mới. | [H] Exploration phụ thuộc rủi ro, khả năng phục hồi, cấp thiết và consent, không phải tỷ lệ cố định. | Mở |
| 05 | Trí nhớ và quên | [U] Quên có chiến lược có thể có ích. | [H] Conditional knowledge có provenance/freshness có thể tốt hơn fact-only memory. | Mở |
| 06 | Thành công và thất bại | [U] Cả thành công lẫn thất bại đều có giá trị học. | [M] Outcome, preference và nguyên nhân không thể suy ra trực tiếp từ nhau. | Mở |
| 07 | Goal discovery | [U] AI nên minh bạch khi deadline/mục tiêu làm giảm khả năng thành công. | [M] AI đề xuất frontier và làm rõ hard/soft constraint; không tự đổi goal. | Mở |
| 08 | Hệ mục tiêu | [U] Các mục tiêu dùng chung nguồn lực, nhưng người dùng cần quyền tách biệt. | [H] Coordinated planning chỉ nên đề xuất trade-off; không mặc định joint optimization hay common engine. | Mở |
| 09 | Hiểu người dùng | [U] AI cần chủ động suy luận để cải thiện. | [M] “Hiểu toàn diện” là hiểu có thể kiểm chứng, không phải thu thập tối đa dữ liệu. | Mở |
| 10 | Thích nghi hay phát triển | [U] Thích nghi với ràng buộc thật, nhưng hỗ trợ người dùng cải thiện trở ngại có thể thay đổi. | [M] Không gắn nhãn hành vi vội; phân biệt ràng buộc, năng lực, sở thích, giá trị và nguyên nhân chưa rõ. | Mở |
| 11 | Quyền tự chủ người dùng | [U] Dùng AI không đồng nghĩa mất kỹ năng. | [H] Cách tương tác với AI ảnh hưởng skill formation; cần đo quyền hiểu, phản biện và kiểm soát, không chỉ completion. | Mở; [E?] cần kiểm nguồn đã nhắc |
| 12 | Độ chi tiết của plan | [U] Tầm nhìn xa nhưng không giả vờ chắc chắn. | [H] Granularity nên phụ thuộc bất định, hậu quả, chi phí đổi và phụ thuộc, không chỉ time horizon. | Mở |
| 13 | Ranh giới thích nghi | [U] Không tự coi mọi lệch plan là lỗi. | [M] Deviation là natural experiment tiềm năng; các quyết định an toàn/cost cao cần guardrail và consent. | Mở |
| 14 | Tái tạo có cấu trúc | [U] Không xóa–sinh lại mù quáng. | [H] So sánh local repair, schedule re-optimization và structured regeneration theo stability, outcome, cost. | Mở |
| 15 | Đối tượng trung tâm | [U] Quản lý sự tích lũy/phát triển giá trị; roadmap là công cụ. | [M] Giá trị có thể suy giảm, chuyển hóa hoặc phục hồi; không đồng nhất goal achievement với capability development. | Tạm đồng thuận khái niệm, chưa là thiết kế |
| 16 | Khám phá tiềm năng | [U] AI nên chủ động chỉ ra cơ hội/mục tiêu người dùng chưa nhận ra. | [M] Phân biệt discovery, evaluation, persuasion và opportunity filtering; quyền chọn vẫn thuộc người dùng. | Mở |
| 17 | Hiện tại và tương lai | [U] Đề xuất value mở cơ hội nhưng cân bằng với mục tiêu cấp thiết. | [H] Dynamic allocation cần xét urgency, irreversibility, opportunity cost, uncertainty và recoverability. | Mở |
| 18 | Tái sử dụng tri thức | [U] Không cần sinh hoàn toàn mới nếu không có yếu tố đặc biệt; dựa trên tích lũy cá nhân/cộng đồng. | [M] Reuse ở knowledge/resource/component/strategy/experience/reasoning/plan khác nhau; phải nhận ra ngoại lệ trước khi reuse. | Mở |
| 19 | Học phương pháp | [U] AI nên học sâu phương pháp và thử nghiệm để cải thiện phương pháp. | [H] Tích lũy knowledge, procedural knowledge và meta-knowledge; chưa chứng minh được novelty hay causal benefit. | Mở |
| 20 | Quyền tự chủ của AI | [U] Ban đầu human validation, sau đó AI có thể tự so với phiên bản trước. | [M] Autonomy chỉ tăng theo evidence và risk của từng loại thay đổi; cần rollback, audit và safety floor. | Mở |
| 21 | Hàm đánh giá | [U] Ưu tiên đạt mục tiêu, phát triển con người và giá trị tích lũy; mỗi người có tiêu chí riêng. | [M] Không gom vội thành một score; AI không được “tiến bộ” bằng cách đổi định nghĩa tiến bộ. | Mở |
| 22 | Kiểm chứng bằng thực nghiệm | [U] Ưu tiên khám phá điều có thể cải thiện lớn cho người dùng và cần thực nghiệm để kiểm chứng. | [M] Quan sát chỉ cho association; causal claims cần experimental/quasi-experimental design, outcome định nghĩa trước và human oversight. | Đủ để chuyển sang synthesis có điều kiện |

### 10.2. Brainstorming Exit Review — PASS WITH CONDITIONS

**Kết quả:** **PASS WITH CONDITIONS**. Brainstorming đã tạo được không gian vấn đề, trade-off, giả thuyết và danh sách rủi ro đủ để chuyển sang **Research Synthesis**. Kết quả này **không** chốt topic, research gap, baseline, kiến trúc hoặc common engine cho FocusFlow/CofFlow.

| Điều kiện exit | Đánh giá | Căn cứ trong hồ sơ | Việc còn phải làm trước khi khóa baseline |
| --- | --- | --- | --- |
| Mục tiêu/triết lý được nêu rõ | PASS | CP 01–02, 15–17, 21 | Chuyển thành câu hỏi nghiên cứu có thể đo. |
| Không gian vấn đề và trade-off đủ rộng | PASS | CP 03–14, 18–20 | Giảm thành một problem statement khả thi. |
| Tách FocusFlow và CofFlow | PASS | CP 01, 08, 15 | Giữ hai nhánh độc lập; không suy ra shared engine. |
| Có candidate hypotheses và cách phản chứng | PASS | H1–H7, CP 14, 17–22 | Chọn giả thuyết sau literature review, không trước. |
| Novelty/research gap được xác minh | FAIL (điều kiện) | Mục 6, 8; các [E?] | Literature review có truy nguồn primary, so sánh claim–method–evaluation. |
| Baseline, outcome và protocol thực nghiệm | PARTIAL (điều kiện) | CP 14, 21–22 | Pre-register câu hỏi, outcome, baseline, tiêu chí dừng và phân tích. |
| Ethics, consent, privacy, autonomy | PARTIAL (điều kiện) | CP 04, 09–11, 13, 20 | Risk classification, consent/opt-out, data minimization, rollback và human approval. |
| Feasibility theo thời gian/dữ liệu | PARTIAL (điều kiện) | Mục 6–7 | Chốt data access, pilot, chi phí và phạm vi trước topic selection. |

**Điều kiện chuyển Stage tiếp theo:**

1. Lập Research Backlog từ các câu hỏi mở thay vì tiếp tục mở thêm nhánh trong phiên synthesis.
2. Thực hiện tối đa 2 phiên **Research Synthesis** để tạo candidate problem statements; chưa “đóng baseline”.
3. Thực hiện tối đa 3 phiên **Literature Review** và 3 phiên **Gap Identification** để kiểm chứng novelty, rồi tối đa 2 phiên **Topic Selection**. Chỉ vượt ngân sách khi có evidence mới thay đổi quyết định và có quyết định ghi rõ lý do.
4. Bất kỳ lựa chọn topic/baseline nào cần xác nhận rõ ràng của người dùng.

### 10.3. Research Backlog sau Exit Review

| ID | Câu hỏi/việc cần evidence | Stage đích | Ưu tiên |
| --- | --- | --- | --- |
| RB-01 | Phân rã Value-oriented Planning thành biến, outcome và phạm vi tối thiểu có đo được. | Synthesis | Cao |
| RB-02 | Kiểm chứng hiện trạng literature về adaptive planning/plan repair/personalization/AI in Education. | Literature Review | Cao |
| RB-03 | So sánh novelty và feasibility giữa FocusFlow sâu một domain với CofFlow đa domain. | Gap/Topic Selection | Cao |
| RB-04 | Xác định baseline, dữ liệu/pilot và thước đo causal phù hợp cho H1/H2/H7. | Research Design | Cao |
| RB-05 | Thiết kế ethics protocol: consent, opt-out, data minimization, autonomy boundaries, rollback. | Research Design | Cao |
| RB-06 | Chỉ đánh giá shared engine khi có evidence chuyển giao giữa ít nhất hai domain; không coi adapter là generalization. | Gap/Experimentation | Trung bình |

