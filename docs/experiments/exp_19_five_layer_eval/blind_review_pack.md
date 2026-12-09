# Phiếu Đánh giá Mù Độc lập 5 Tầng — FocusFlow (Tier C Spot-Check)

> **Hướng dẫn:** Đánh giá độc lập từng gói `EVAL-01 .. EVAL-NN` theo thang hành vi **1–5** (1 = Lỗi nghiêm trọng, 3 = Đạt chuẩn cơ bản, 5 = Xuất sắc chuẩn sư phạm). Toàn bộ nhãn kịch bản, điểm tự động và siêu dữ liệu hệ thống đã được ẩn.

## Quy trình Hiệu chuẩn Người – Giám khảo AI (Calibration Guide)

- **Quadratic Weighted Kappa (QWK $\kappa_w$):** Mục tiêu $\ge 0.75$ trên thang 1–5.
- **Cohen's $\kappa$ nhị phân** tại ngưỡng đạt $\ge 3.5 / 5.0$: Mục tiêu $\ge 0.80$.
- **MAE & Signed Bias:** Mục tiêu $\text{MAE} \le 0.50$ và $|\text{Bias}| \le 0.35$.

---

## EVAL-01

### 1. Mục tiêu & Ràng buộc Đầu vào
- **Tiêu đề:** Hệ thống hóa Luật Doanh nghiệp 2020, Luật Đầu tư, Thương mại, Lao động & Giải quyết Tranh chấp M&A
- **Mô tả:** Nắm trọn bộ pháp luật kinh doanh Việt Nam trong 4 tuần cho người mới bắt đầu: Luật Doanh nghiệp 2020 (các loại hình công ty TNHH/Cổ phần, quản trị nội bộ, thẩm quyền ĐHĐCĐ/HĐQT, giao dịch với người có liên quan), Luật Đầu tư 2020 (ngành nghề có điều kiện, IRC/ERC), Luật Thương mại (hợp đồng mua bán, chế tài phạt vi phạm/bồi thường), Bộ luật Lao động 2019 (HĐLĐ, kỷ luật, chấm dứt hợp đồng) và tố tụng trọng tài thương mại M&A.
- **Trình độ:** BEGINNER | **Thời hạn:** 2026-12-14 → 2027-01-11 | **Phiên tối ưu:** 60 phút

### 2. Tầng 1 — Cột mốc (Milestones)
- **#1 Loại hình doanh nghiệp & Gia nhập thị trường** (150 phút) — Outcomes: Phân biệt công ty TNHH một/hai thành viên và cổ phần; Lập bảng so sánh điều kiện cấp ERC và IRC; Xác định cấu trúc vốn điều lệ và cổ phần
- **#2 Quản trị công ty & Giao dịch với người có liên quan** (210 phút) — Outcomes: Lập bảng phân định thẩm quyền ĐHĐCĐ, HĐQT, Giám đốc; Xác định tỷ lệ biểu quyết thông qua nghị quyết; Kiểm tra điều kiện chấp thuận giao dịch liên quan
- **#3 Hợp đồng mua bán hàng hóa & Chế tài thương mại** (150 phút) — Outcomes: Đọc hiểu điều khoản giao hàng, chuyển rủi ro cơ bản; Phân biệt phạt vi phạm và bồi thường thiệt hại; Xác định căn cứ miễn trách nhiệm do bất khả kháng
- **#4 Hợp đồng lao động, Kỷ luật & Chấm dứt hợp đồng** (120 phút) — Outcomes: Phân biệt các loại hợp đồng lao động theo BLLĐ 2019; Nắm đúng trình tự, thời hiệu xử lý kỷ luật; Tính đúng thời hạn báo trước khi chấm dứt HĐLĐ
- **#5 Phân tích tình huống tranh chấp quản trị công ty** (180 phút) — Outcomes: Xác định điều luật áp dụng cho tranh chấp cổ đông; Phân tích hiệu lực nghị quyết ĐHĐCĐ bị khởi kiện; Đề xuất phương án xử lý vi phạm nghĩa vụ quản lý

### 3. Tầng 2 — Nhiệm vụ & Học liệu mẫu (Tasks & Resources)
- `[THEORY]` **Hệ thống hóa pháp lý các loại hình doanh nghiệp và cấu trúc vốn** (75 phút, ngày `2026-12-15`) — Tiêu chí: Ghi chú đầy đủ các điều luật trọng tâm của Luật Doanh nghiệp 2020 về 3 loại hình doanh nghiệp và phân biệt được vốn điều lệ với các loại cổ phần. | Học liệu: https://www.postgresqltutorial.com/
- `[PRACTICE]` **Lập bảng so sánh loại hình doanh nghiệp và điều kiện cấp ERC, IRC** (75 phút, ngày `2026-12-19`) — Tiêu chí: Hoàn thành bảng so sánh 3 loại hình doanh nghiệp (tiêu chí: số lượng thành viên/cổ đông, trách nhiệm hữu hạn, khả năng huy động vốn, cấu trúc vốn) và bảng đối chiếu điều kiện cấp ERC và IRC. | Học liệu: https://www.postgresqltutorial.com/
- `[THEORY]` **Hệ thống hóa thẩm quyền ĐHĐCĐ, HĐQT, Giám đốc & Tỷ lệ biểu quyết** (60 phút, ngày `2026-12-22`) — Tiêu chí: Hoàn thành bảng so sánh phân định thẩm quyền giữa ĐHĐCĐ, HĐQT, Giám đốc và ghi chú chính xác các mốc tỷ lệ biểu quyết (50%, 65%, v.v.). | Học liệu: https://www.postgresqltutorial.com/
- `[THEORY]` **Điều kiện chấp thuận giao dịch với người có liên quan** (60 phút, ngày `2026-12-24`) — Tiêu chí: Liệt kê đầy đủ các nhóm người có liên quan và lập sơ đồ điều kiện chấp thuận giao dịch theo ngưỡng giá trị tài sản.
- `[PRACTICE]` **Thực hành giải bài tập tình huống thẩm quyền & giao dịch liên quan** (90 phút, ngày `2026-12-26`) — Tiêu chí: Giải đúng 3 bài tập tình huống xác định thẩm quyền phê duyệt nghị quyết và kiểm tra điều kiện chấp thuận giao dịch liên quan.
- `[THEORY]` **Hệ thống hóa Luật Thương mại 2005 và lập bảng so sánh chế tài hợp đồng** (60 phút, ngày `2026-12-29`) — Tiêu chí: Hoàn thành ghi chú tóm tắt các điều khoản cốt lõi của Luật Thương mại 2005 (giao hàng, chuyển rủi ro, bất khả kháng) và 1 bảng so sánh phạt vi phạm với bồi thường thiệt hại theo các tiêu chí: căn cứ áp dụng, mức giới hạn tối đa, nghĩa vụ chứng minh thiệt hại và khả năng áp dụng đồng thời. | Học liệu: https://www.postgresqltutorial.com/
- `[PRACTICE]` **Thực hành rà soát và sửa lỗi hợp đồng mua bán hàng hóa mẫu** (90 phút, ngày `2026-12-31`) — Tiêu chí: Hoàn thành bản rà soát và sửa lỗi 1 hợp đồng mua bán mẫu, chỉ rõ các điểm sai hoặc thiếu sót về điều khoản giao hàng/chuyển rủi ro, mức phạt vi phạm vượt trần luật định, điều kiện bồi thường thiệt hại và phạm vi bất khả kháng kèm phương án sửa đổi cụ thể. | Học liệu: https://www.postgresqltutorial.com/
- `[THEORY]` **Hệ thống hóa BLLĐ 2019: Loại HĐLĐ, Kỷ luật & Thời hạn báo trước** (60 phút, ngày `2027-01-02`) — Tiêu chí: Hoàn thành bảng so sánh 2 loại HĐLĐ, sơ đồ trình tự/thời hiệu xử lý kỷ luật và bảng tra cứu thời hạn báo trước khi chấm dứt HĐLĐ. | Học liệu: https://realpython.com/defining-your-own-python-function/, https://www.postgresqltutorial.com/

### 4. Tầng 3 — Kiểm chứng Kiến thức (Prove Mode)
- **q1 (CONCEPTUAL):** Hãy giải thích bằng lời của bạn sự khác biệt cốt lõi về cấu trúc vốn và khả năng huy động vốn giữa công ty TNHH (một/hai thành viên) và công ty cổ phần theo Luật Doanh nghiệp 2020.
- **q2 (EXAMPLE):** Hãy nêu một ví dụ về lỗi sai thường gặp khi nhầm lẫn giữa Giấy chứng nhận ERC và Giấy chứng nhận IRC trong thủ tục gia nhập thị trường của doanh nghiệp có vốn đầu tư nước ngoài, đồng thời chỉ ra cách khắc phục đúng.
- **q3 (APPLICATION):** Một nhóm 4 nhà sáng lập (trong đó có 1 nhà đầu tư nước ngoài) muốn thành lập doanh nghiệp tại Việt Nam và dự định sẽ gọi vốn rộng rãi từ nhiều nhà đầu tư trong tương lai. Bạn hãy tư vấn cho họ nên chọn loại hình doanh nghiệp nào và cần xin những loại giấy chứng nhận nào để gia nhập thị trường? Giải thích ngắn gọn lý do.
- **Đối chứng chấm điểm:** Bài chuẩn đạt `PASSED` (96/100) vs Bài hời hợt/sai đạt `NEEDS_REVIEW` (21/100).

### 5. Tầng 4 — Phản tư Tuần (Weekly Review)
- **Tuần 1 — Điểm mạnh:** Tuần vừa qua bạn khá bận rộn với các cuộc họp cuối năm, nhưng bạn vẫn giữ được sự kết nối với mục tiêu học tập qua việc tải và xem lướt văn bản Luật Doanh nghiệp, đồng thời hoàn thành 1 bài kiểm tra kiến thức và 1 lần phản tư. Xu hướng học tập tuần này ổn định so với kỳ trước.
- **Tuần 1 — Nút thắt:** Điểm nghẽn chính trong tuần là bạn chưa có phiên học thực hành nào trên hệ thống (0 phút hoàn thành so với 240 phút dự kiến, 0 trên 3 nhiệm vụ được hoàn thành, tỷ lệ bám sát đạt 0.0%). Hiện tại, mức độ thành thạo trung bình của 4 khái niệm đang ở mức 19.8%, trong đó khái niệm có mức thành thạo thấp nhất là "Giấy chứng nhận ERC". Ngoài ra, bài kiểm tra kiến thức vừa qua đạt điểm trung bình 21.0 và cần được xem lại. Hệ thống cũng chưa ghi nhận dữ liệu về tỷ lệ thực hiện cam kết từ kỳ trước.
- **Tuần 1 — Đề xuất:** Để khởi động lại nhịp học nhẹ nhàng trong tuần tới, bạn hãy đặt mục tiêu hoàn thành ít nhất 3 phiên học. Bạn có thể chia nhỏ thời gian để vừa đọc kỹ lại phần văn bản Luật Doanh nghiệp đã tải, vừa ôn tập trực tiếp khái niệm "Giấy chứng nhận ERC" và làm lại phần kiểm tra kiến thức để củng cố nền tảng.
- **Tuần 2 — Điểm mạnh:** Tuần này bạn đã có sự chủ động trong việc tự nhìn nhận lại quá trình học qua phần phản tư, nhận ra cần thu hẹp phạm vi để tập trung vào Luật Doanh nghiệp trước. Dù thời lượng học được ghi nhận là 0 phút (tương đương mức ổn định so với kỳ trước), bạn vẫn thực hiện 1 bài kiểm tra kiến thức và đang có 4 khái niệm ở mức Mới bắt đầu với mức độ thành thạo trung bình là 19.8%. Hiện tại hệ thống chưa ghi nhận tín hiệu tích cực nổi bật nào và phần chia sẻ khó khăn của bạn vẫn đang để trống.
- **Tuần 2 — Nút thắt:** Điểm nghẽn chính trong tuần qua là bạn chưa có phiên học thực hành nào được hoàn thành (0 trên 3 nhiệm vụ và 0 trên 240 phút theo kế hoạch, tỷ lệ tuân thủ 0.0%). Bài kiểm tra kiến thức đạt điểm trung bình 21.0 và cần được củng cố thêm, đặc biệt là khái niệm "Giấy chứng nhận ERC" đang có mức thành thạo thấp nhất. Về cam kết kỳ trước, cả 3 mục tiêu gồm hoàn thành ít nhất 3 phiên học, dành 1 phiên ôn tập "Giấy chứng nhận ERC" và xem lại bài kiểm tra kiến thức đều chưa đạt.
- **Tuần 2 — Đề xuất:** Để tạo đà cho tuần tới, bạn hãy bắt đầu từ những bước nhỏ và vừa sức nhất theo đúng định hướng thu hẹp phạm vi vào Luật Doanh nghiệp. Mục tiêu trọng tâm là hoàn thành ít nhất 3 phiên học trong kỳ tới, đồng thời ưu tiên ôn lại các kiến thức còn yếu.

### 6. Tầng 5 — Phản tư Tháng (Monthly Review)
- **Điểm mạnh:** Trong tháng vừa qua (31 ngày), dù chưa có phiên học thực hành nào nhưng bạn vẫn duy trì được 2 lần nhìn lại hàng tuần và thực hiện 1 lần kiểm tra kiến thức. Đặc biệt, bạn đã nhận diện rất rõ tình hình của mình qua phần tự phản tư rằng cần kích hoạt lại việc học bằng những phiên ngắn. Đây là điểm tựa tốt để bạn bắt đầu lại nhịp học trong tháng tới.
- **Nút thắt:** Điểm nghẽn chính của tháng này là bạn chưa có phiên học thực hành nào: thời lượng học hoàn thành là 0 phút so với kế hoạch 960 phút, hoàn thành 0/13 nhiệm vụ (tỷ lệ tuân thủ kế hoạch đạt 0.0%) và tỷ lệ giữ cam kết hàng tuần đạt 0.0%. Hiện tại, chỉ số tỷ lệ thực hiện hành động cũng đang thiếu dữ liệu do chưa có hoạt động thực hành. Về kiến thức, mức thành thạo trung bình đang ở mức 19.8% với cả 4 khái niệm ở mức mới bắt đầu, trong đó khái niệm thấp nhất là "Giấy chứng nhận ERC". Bài kiểm tra kiến thức duy nhất trong tháng đạt điểm trung bình 21.0 và đang cần xem lại. Xu hướng học tập hiện tại đang ổn định so với kỳ trước.
- **Đề xuất:** Chiến lược quan trọng nhất cho tháng tới là hạ thấp rào cản để bắt đầu lại thói quen học tập thay vì đặt mục tiêu quá lớn ngay lập tức. Bạn hãy tập trung hoàn thành ít nhất 3 phiên học trong kỳ tới bằng các phiên ngắn, vừa sức. Song song đó, hãy ưu tiên ôn tập lại khái niệm "Giấy chứng nhận ERC" và làm lại bài kiểm tra kiến thức đang cần xem lại để cải thiện mức thành thạo từ 19.8% lên cao hơn.

### Phiếu Chấm Điểm (1–5)
| Tầng | Tiêu chí trọng tâm | Điểm (1–5) | Lỗi sư phạm nghiêm trọng (nếu có) |
|---|---|---|---|
| Tầng 1 | Cột mốc (B1.1–B1.4) | ___ | |
| Tầng 2 | Nhiệm vụ, Học liệu & Lịch (B2.1–B2.6) | ___ | |
| Tầng 3 | Kiểm chứng Kiến thức (B3.1–B3.4) | ___ | |
| Tầng 4 | Phản tư Tuần (B4.1–B4.4) | ___ | |
| Tầng 5 | Phản tư Tháng (B5.1–B5.4) | ___ | |

---

## EVAL-02

### 1. Mục tiêu & Ràng buộc Đầu vào
- **Tiêu đề:** Human Biochemistry: Cellular Metabolism, Bioenergetics & Enzyme Regulation
- **Mô tả:** Learn foundational human cellular metabolism in 5 weeks using focused 25-minute micro-sessions: ATP bioenergetics and enzyme kinetics, glycolysis and gluconeogenesis regulation, pyruvate dehydrogenase and the citric acid (Krebs) cycle, oxidative phosphorylation, and lipid/amino acid integration.
- **Trình độ:** BEGINNER | **Thời hạn:** 2026-12-14 → 2027-01-18 | **Phiên tối ưu:** 25 phút

### 2. Tầng 1 — Cột mốc (Milestones)
- **#1 Năng lượng sinh học ATP & Động học Enzyme** (240 phút) — Outcomes: Tính toán biến thiên năng lượng tự do và ATP; Phân tích đồ thị Michaelis-Menten và chất ức chế; Giải thích cơ chế điều hòa dị lập thể enzyme
- **#2 Đường phân & Điều hòa Enzyme giới hạn tốc độ** (270 phút) — Outcomes: Vẽ sơ đồ 10 phản ứng đường phân từ trí nhớ; Xác định vai trò HK, PFK-1 và Pyruvate Kinase; Phân tích tác động điều hòa của insulin và glucagon
- **#3 Tân tạo đường & Chuỗi điều phối đối nghịch** (240 phút) — Outcomes: Đối chiếu enzyme bypass của tân tạo đường và đường phân; Giải thích chu trình Cori và điều hòa Fructose-2,6-bisphosphate; Liên hệ bệnh lý thiếu hụt G6Pase với hạ đường huyết
- **#4 Phức hợp PDH & Chu trình Acid Citric (Krebs)** (270 phút) — Outcomes: Nêu 5 coenzyme của phức hợp Pyruvate Dehydrogenase; Phác thảo 8 bước chu trình Krebs và sản lượng khử; Xác định điểm điều hòa dị lập thể và thiếu hụt thiamine
- **#5 Chuỗi truyền Electron & Phosphoryl hóa Oxy hóa** (270 phút) — Outcomes: Mô tả dòng electron và bơm proton qua phức hợp I-IV; Tính tổng ATP từ NADH và FADH2 qua ATP synthase; Phân tích tác động của chất ức chế và chất tách cặp
- **#6 Tích hợp Lipid, Acid Amin & Tổng ôn Lâm sàng** (270 phút) — Outcomes: Liên kết beta-oxy hóa và thể ceton với chu trình Krebs; Hiểu khử amin oxy hóa và chu trình ure; Giải ca lâm sàng trạng thái no và đói

### 3. Tầng 2 — Nhiệm vụ & Học liệu mẫu (Tasks & Resources)
- `[THEORY]` **Lý thuyết Năng lượng sinh học ATP & Động học Enzyme** (75 phút, ngày `2026-12-14`) — Tiêu chí: Tóm tắt được công thức ΔG, ý nghĩa Km/Vmax và phân biệt được các loại chất ức chế enzyme. | Học liệu: https://realpython.com/defining-your-own-python-function/
- `[PRACTICE]` **Thực hành tính toán ATP & Phân tích đồ thị Enzyme** (90 phút, ngày `2026-12-16`) — Tiêu chí: Hoàn thành chính xác bài tập tính ΔG và phác thảo đúng đồ thị Lineweaver-Burk cho các dạng ức chế.
- `[REVIEW]` **Ôn tập chủ động Điều hòa dị lập thể & Tổng kết ATP** (75 phút, ngày `2026-12-18`) — Tiêu chí: Phác thảo lại đúng cơ chế điều hòa dị lập thể và đạt tối thiểu 85% câu hỏi ôn tập.
- `[THEORY]` **Lý thuyết nền tảng: 10 phản ứng đường phân & Enzyme giới hạn tốc độ** (90 phút, ngày `2026-12-19`) — Tiêu chí: Liệt kê đúng 10 chất chuyển hóa theo thứ tự, tính được sản lượng ròng 2 ATP và 2 NADH, và giải thích được vì sao HK, PFK-1, Pyruvate Kinase là các bước một chiều.
- `[PRACTICE]` **Thực hành: Vẽ sơ đồ đường phân & Phân tích điều hòa Insulin/Glucagon** (90 phút, ngày `2026-12-22`) — Tiêu chí: Tự vẽ hoàn chỉnh sơ đồ 10 bước đường phân không nhìn tài liệu với độ chính xác 100% và giải thích đúng cơ chế phosphoryl hóa/khử phosphoryl hóa dưới tác động của insulin và glucagon.
- `[REVIEW]` **Ôn tập củng cố: Active Recall & Ca lâm sàng điều hòa đường phân** (90 phút, ngày `2026-12-24`) — Tiêu chí: Hoàn thành bài kiểm tra tự luận/active recall đạt tối thiểu 90% về sơ đồ đường phân, vai trò HK/PFK-1/Pyruvate Kinase và tác động của insulin/glucagon.
- `[THEORY]` **Lý thuyết 4 enzyme bypass của tân tạo đường và đối chiếu đường phân** (75 phút, ngày `2027-01-02`) — Tiêu chí: Liệt kê chính xác 4 enzyme bypass tương ứng với 3 bước bất thuận nghịch của đường phân và nêu đúng vị trí bào quan diễn ra.
- `[PRACTICE]` **Thực hành vẽ sơ đồ điều hòa Fructose-2,6-bisphosphate và chu trình Cori** (90 phút, ngày `2027-01-05`) — Tiêu chí: Hoàn thành sơ đồ tự vẽ không nhìn tài liệu thể hiện đúng chiều tác động của Fructose-2,6-bisphosphate và chu trình Cori. | Học liệu: https://realpython.com/defining-your-own-python-function/

### 4. Tầng 3 — Kiểm chứng Kiến thức (Prove Mode)
- **q1 (CONCEPTUAL):** Bằng lời của bạn, hãy giải thích bản chất của phản ứng ghép cặp năng lượng: tại sao việc thủy phân ATP (có biến thiên năng lượng tự do âm) lại có thể thúc đẩy một phản ứng thu năng lượng diễn ra trong tế bào?
- **q2 (EXAMPLE):** Hãy lấy ví dụ minh họa sự khác biệt giữa chất ức chế cạnh tranh và chất ức chế không cạnh tranh dựa trên sự thay đổi của các thông số Km và Vmax trên đồ thị Lineweaver-Burk, đồng thời chỉ ra một lỗi sai thường gặp khi xác định các thông số này từ đồ thị.
- **q3 (APPLICATION):** Giả sử trong một con đường chuyển hóa tạo năng lượng, nồng độ ATP trong tế bào đột ngột tăng rất cao. Hãy vận dụng cơ chế điều hòa dị lập thể để giải thích cách enzyme chủ chốt của con đường này tự điều chỉnh hoạt động nhằm tránh lãng phí cơ chất.
- **Đối chứng chấm điểm:** Bài chuẩn đạt `PASSED` (100/100) vs Bài hời hợt/sai đạt `NEEDS_REVIEW` (29/100).

### 5. Tầng 4 — Phản tư Tuần (Weekly Review)
- **Tuần 1 — Điểm mạnh:** Bạn đã hoàn thành 3 phiên học (295 phút / 360 phút kế hoạch).
- **Tuần 1 — Nút thắt:** Điểm nghẽn chính trong tuần qua là tỷ lệ bám sát lịch học mới đạt 75.0% (hoàn thành 295 trên 360 phút dự kiến). Ngoài ra, hiện chưa có dữ liệu về tỷ lệ thực hiện cam kết từ kỳ trước do chưa có cam kết nào được ghi nhận, và phần chia sẻ khó khăn trong phản tư của bạn cũng đang để trống.
- **Tuần 1 — Đề xuất:** Hoàn thành ít nhất 80% nhiệm vụ theo kế hoạch. Học tối thiểu 325 phút trong kỳ tới.
- **Tuần 2 — Điểm mạnh:** Tuần qua bạn đã bám sát kế hoạch rất tốt khi hoàn thành 4/4 nhiệm vụ (đạt tỷ lệ 100.0%) với tổng thời gian học 324 phút, tăng 9.8% so với mức 295 phút của tuần trước và giữ xu hướng ổn định. Mức độ thành thạo trung bình của bạn đạt 100.0%, cùng với 1 bài kiểm tra kiến thức đạt 100.0 điểm. Đối với cam kết kỳ trước, bạn đã đạt mục tiêu hoàn thành ít nhất 80% nhiệm vụ theo kế hoạch (thực tế đạt 100.0%). Đặc biệt, thật đáng khen ngợi khi bạn đã tự vẽ lại toàn bộ chu trình TCA và gradient proton từ trí nhớ với sự tiến bộ đều đặn mỗi ngày.
- **Tuần 2 — Nút thắt:** Tỷ lệ tuân thủ kế hoạch đạt 100.0%.
- **Tuần 2 — Đề xuất:** Để tiếp tục phát huy sự ổn định và chinh phục mục tiêu học tối thiểu 356 phút trong kỳ tới, bạn hãy phân bổ thêm một chút thời gian vào lịch học hằng ngày để bù đắp khoảng cách nhỏ từ tuần trước, đồng thời duy trì nhịp độ hoàn thành nhiệm vụ và thói quen tự kiểm tra kiến thức.

### 6. Tầng 5 — Phản tư Tháng (Monthly Review)
- **Điểm mạnh:** Chúc mừng bạn đã có một tháng học tập rất ấn tượng! Tổng thời lượng học của bạn đạt 1238 phút trên 1440 phút dự kiến, với 15 buổi học hoàn thành trong 31 ngày (tỷ lệ tuân thủ kế hoạch đạt 88.2%). Thời lượng học tháng này tăng 22.0% so với kỳ trước (1015 phút), cho thấy sự tiến bộ rõ rệt. Đặc biệt, bạn đã hoàn thành bài kiểm tra kiến thức cột mốc với điểm số tuyệt đối 100.0% và duy trì mức độ thành thạo trung bình đạt 100.0% trên cả 4 khái niệm. Việc duy trì các phiên học ngắn hàng ngày như bạn chia sẻ đã giúp bạn phân bổ thời gian rất cân bằng giữa Lý thuyết (410 phút), Thực hành (410 phút) và Ôn tập (418 phút), không để tồn đọng nhiệm vụ quá hạn nào.
- **Nút thắt:** Nhìn chung trong tháng qua không có điểm nghẽn nổi bật nào cản trở tiến độ của bạn. Tuy nhiên, tỷ lệ thực hiện cam kết hàng tuần hiện đang ở mức 50.0% (với 2 lần tổng kết tuần). Ngoài ra, hệ thống hiện chưa có dữ liệu về tỷ lệ theo dõi hành động (chỉ số này đang trống) và bạn chưa ghi nhận thêm các bài ôn tập bổ sung (0 nhiệm vụ ôn tập lại), nên chúng ta có thể chú ý hơn đến việc duy trì nhịp tổng kết đều đặn mỗi tuần.
- **Đề xuất:** Để tiếp tục đà tăng trưởng này trong tháng tới, bạn hãy điều chỉnh chiến lược bằng cách giữ vững thói quen học ngắn hàng ngày nhưng đặt mục tiêu nâng tổng thời lượng học lên tối thiểu 1362 phút. Song song đó, bạn hãy dành thời gian thực hiện tổng kết hàng tuần đều đặn hơn để nâng tỷ lệ giữ cam kết hàng tuần từ 50.0% lên cao hơn nữa.

### Phiếu Chấm Điểm (1–5)
| Tầng | Tiêu chí trọng tâm | Điểm (1–5) | Lỗi sư phạm nghiêm trọng (nếu có) |
|---|---|---|---|
| Tầng 1 | Cột mốc (B1.1–B1.4) | ___ | |
| Tầng 2 | Nhiệm vụ, Học liệu & Lịch (B2.1–B2.6) | ___ | |
| Tầng 3 | Kiểm chứng Kiến thức (B3.1–B3.4) | ___ | |
| Tầng 4 | Phản tư Tuần (B4.1–B4.4) | ___ | |
| Tầng 5 | Phản tư Tháng (B5.1–B5.4) | ___ | |

---

## EVAL-03

### 1. Mục tiêu & Ràng buộc Đầu vào
- **Tiêu đề:** Cloud Kubernetes Security Hardening: RBAC, Pod Security, NetworkPolicy & Runtime Defense
- **Mô tả:** Harden a production Kubernetes cluster in 6 weeks: least-privilege RBAC and Workload Identity, Pod Security Standards (Restricted profile), default-deny NetworkPolicies, container supply-chain signing with Cosign/Kyverno, and runtime anomaly detection with Falco.
- **Trình độ:** INTERMEDIATE | **Thời hạn:** 2026-12-14 → 2027-01-25 | **Phiên tối ưu:** 60 phút

### 2. Tầng 1 — Cột mốc (Milestones)
- **#1 Thiết lập kind Lab, CIS Audit & Least-Privilege RBAC** (390 phút) — Outcomes: Dựng cluster kind và quét CIS với kube-bench; Loại bỏ cluster-admin, thiết lập RBAC tối thiểu; Cấu hình Workload Identity an toàn cho pod
- **#2 Pod Security Standards (Restricted) & Chống Container Escape** (390 phút) — Outcomes: Tái hiện container escape qua privileged pod và hostPath; Áp dụng Pod Security Admission mức Restricted; Cấu hình seccompProfile RuntimeDefault và drop ALL capabilities
- **#3 Default-Deny NetworkPolicy & Cô lập L7 với Cilium** (420 phút) — Outcomes: Tái hiện tấn công lateral movement giữa các namespace; Áp dụng default-deny Ingress và Egress NetworkPolicy; Thiết lập Cilium L7 policy giới hạn HTTP/DNS
- **#4 Ký Image với Cosign & Admission Control qua Kyverno** (390 phút) — Outcomes: Ký và kiểm chứng container image bằng Cosign keyless; Viết Kyverno ClusterPolicy xác thực chữ ký image; Chặn triển khai image chưa ký trên cluster
- **#5 Phát hiện Bất thường Runtime với Falco** (360 phút) — Outcomes: Triển khai Falco giám sát syscall trên cluster kind; Viết rule phát hiện mở shell, đọc file nhạy cảm; Kiểm chứng cảnh báo Falco khi mô phỏng tấn công
- **#6 Tổng hợp Hardening Cluster & Kiểm định CIS >= 90%** (420 phút) — Outcomes: Tích hợp RBAC, PSS, NetworkPolicy, Kyverno và Falco; Khắc phục các mục fail từ báo cáo kube-bench; Diễn tập tấn công-phòng thủ toàn diện trên cluster

### 3. Tầng 2 — Nhiệm vụ & Học liệu mẫu (Tasks & Resources)
- `[THEORY]` **Nắm vững kiến trúc RBAC, Workload Identity và CIS Benchmark** (60 phút, ngày `2026-12-14`) — Tiêu chí: Tóm tắt được sự khác biệt giữa Role và ClusterRole, rủi ro của cluster-admin và các nhóm kiểm tra chính trong CIS Benchmark. | Học liệu: #knowledge-source-01a25907-d23c-79c7-9cbd-6adc35b399d6, https://kubernetes.io/docs/concepts/overview/
- `[PRACTICE]` **Dựng cluster kind và quét CIS nền với kube-bench** (90 phút, ngày `2026-12-14`) — Tiêu chí: Cluster kind hoạt động bình thường và xuất được báo cáo kube-bench đầy đủ các mục PASS/FAIL/WARN ban đầu. | Học liệu: #knowledge-source-01a25907-d23c-79c7-9cbd-6adc35b399d6
- `[PRACTICE]` **Loại bỏ cluster-admin và thiết lập RBAC tối thiểu** (90 phút, ngày `2026-12-16`) — Tiêu chí: Không còn workload nào gắn cluster-admin; lệnh kubectl auth can-i xác nhận ServiceAccount chỉ có quyền tối thiểu cần thiết. | Học liệu: #knowledge-source-01a25907-d23c-79c7-9cbd-6adc35b399d6, https://kubernetes.io/docs/concepts/overview/
- `[PRACTICE]` **Cấu hình Workload Identity an toàn và kiểm thử leo thang quyền** (90 phút, ngày `2026-12-19`) — Tiêu chí: Pod không tự động mount token khi không cần thiết và kịch bản thử nghiệm leo thang quyền từ ServiceAccount bị từ chối (Forbidden). | Học liệu: #knowledge-source-01a25907-d23c-79c7-9cbd-6adc35b399d6, https://kubernetes.io/docs/concepts/overview/
- `[REVIEW]` **Ôn tập kết quả kube-bench và tổng kết hardening RBAC** (60 phút, ngày `2026-12-19`) — Tiêu chí: Ghi nhận được báo cáo so sánh điểm kube-bench trước và sau khi hardening RBAC, xác nhận 100% các mục kiểm tra RBAC đạt yêu cầu. | Học liệu: #knowledge-source-01a25907-d23c-79c7-9cbd-6adc35b399d6
- `[THEORY]` **Lý thuyết Pod Security Standards (Restricted), Seccomp & Capabilities** (60 phút, ngày `2026-12-19`) — Tiêu chí: Tóm tắt được danh sách các trường securityContext bắt buộc để một Pod vượt qua kiểm tra mức Restricted. | Học liệu: #knowledge-source-01a25907-d23c-79c7-9cbd-6adc35b399d6
- `[PRACTICE]` **Thực hành tái hiện Container Escape qua Privileged Pod & hostPath** (90 phút, ngày `2026-12-21`) — Tiêu chí: Chứng minh được việc đọc tệp tin nhạy cảm trên node từ bên trong container privileged và ghi nhận rủi ro. | Học liệu: #knowledge-source-01a25907-d23c-79c7-9cbd-6adc35b399d6
- `[PRACTICE]` **Áp dụng Pod Security Admission mức Restricted trên Namespace** (90 phút, ngày `2026-12-21`) — Tiêu chí: Lệnh kubectl apply cho Pod privileged hoặc dùng hostPath bị API Server từ chối với thông báo lỗi của PodSecurity. | Học liệu: #knowledge-source-01a25907-d23c-79c7-9cbd-6adc35b399d6

### 4. Tầng 3 — Kiểm chứng Kiến thức (Prove Mode)
- **q1 (CONCEPTUAL):** Hãy giải thích sự khác biệt về phạm vi giữa Role/RoleBinding và ClusterRole/ClusterRoleBinding trong Kubernetes RBAC, đồng thời nêu rõ tại sao việc gán quyền cluster-admin cho ServiceAccount của pod lại vi phạm nguyên lý đặc quyền tối thiểu?
- **q2 (EXAMPLE):** Hãy nêu một lỗi cấu hình phổ biến khi thiết lập RBAC hoặc Workload Identity cho pod có thể dẫn đến leo thang quyền (privilege escalation), và trình bày cách khắc phục cụ thể.
- **q3 (APPLICATION):** Giả sử sau khi chạy kube-bench trên cluster kind, bạn nhận được các cảnh báo FAIL liên quan đến phân quyền ServiceAccount. Bạn sẽ thực hiện quy trình kiểm tra và khắc phục như thế nào để vừa vá lỗ hổng vừa đảm bảo các pod ứng dụng không bị gián đoạn?
- **Đối chứng chấm điểm:** Bài chuẩn đạt `PASSED` (96/100) vs Bài hời hợt/sai đạt `NEEDS_REVIEW` (0/100).

### 5. Tầng 4 — Phản tư Tuần (Weekly Review)
- **Tuần 1 — Điểm mạnh:** Tuần này bạn đã duy trì nhịp học rất tích cực với 382 phút hoàn thành trên 450 phút kế hoạch, tăng 11.0% so với mức 344 phút của tuần trước. Tỷ lệ bám sát kế hoạch đạt 80.0% (hoàn thành 4 trên 5 nhiệm vụ) và không có nhiệm vụ nào bị quá hạn. Đặc biệt, bạn đã dành 287 phút cho 3 nhiệm vụ thực hành và 95 phút cho 1 nhiệm vụ lý thuyết, hoàn thành tốt các bài thực hành về RBAC và Pod Security.
- **Tuần 1 — Nút thắt:** Tỷ lệ tuân thủ kế hoạch đạt 80.0%.
- **Tuần 1 — Đề xuất:** Để khắc phục điểm nghẽn và duy trì đà tăng trưởng trong tuần tới, bạn hãy ưu tiên hoàn thành 1 buổi ôn tập bù cho phần kiến thức kiểm tra chưa đạt về NetworkPolicy, đồng thời đặt mục tiêu học tối thiểu 420 phút để tiếp tục nâng cao thời lượng tích lũy.
- **Tuần 2 — Điểm mạnh:** Tuần vừa qua bạn đã bám sát kế hoạch rất tốt với tỷ lệ hoàn thành 100.0% (5/5 nhiệm vụ) và không có nhiệm vụ nào bị quá hạn. Tổng thời lượng học đạt 418 phút (tăng 9.4% so với mức 382 phút của tuần trước), giữ nhịp độ ổn định so với kỳ trước. Bạn cũng đã hoàn thành tốt cam kết ôn tập bù cho cột mốc kiểm tra kiến thức chưa đạt và xử lý trọn vẹn phần ôn tập về quy tắc egress DNS.
- **Tuần 2 — Nút thắt:** Tỷ lệ tuân thủ kế hoạch đạt 100.0%.
- **Tuần 2 — Đề xuất:** Để cải thiện mức độ thành thạo trong tuần tới, bạn hãy tập trung ôn tập lại cột mốc yếu nhất và làm lại bài kiểm tra kiến thức để đạt ít nhất 1 bài đạt yêu cầu. Đồng thời, bạn hãy duy trì nhịp học đều đặn để đạt mục tiêu tối thiểu 450 phút cho kỳ tới.

### 6. Tầng 5 — Phản tư Tháng (Monthly Review)
- **Điểm mạnh:** Tháng vừa qua bạn đã duy trì nhịp độ học tập rất tích cực với 1602 phút hoàn thành trên tổng số 1800 phút kế hoạch, tăng 11.1% so với kỳ trước (1442 phút). Bạn đã hoàn thành 20/22 nhiệm vụ (đạt tỷ lệ tuân thủ 90.9%) và không để tồn đọng nhiệm vụ quá hạn nào. Mức độ giữ cam kết hàng tuần đạt 66.7% qua 2 lần tổng kết tuần, cho thấy sự bền bỉ đáng khen ngợi.
- **Nút thắt:** Điểm nghẽn chính hiện tại là mức độ thành thạo kiến thức còn thấp, với mức trung bình đạt 0.0% trên cả 5 khái niệm đang ở mức mới bắt đầu. Trong tháng có 1 bài kiểm tra kiến thức nhưng chưa đạt (điểm trung bình 0.0) và cần xem xét lại. Ngoài ra, hiện đang thiếu dữ liệu về tỷ lệ hoàn thành các hành động cam kết từ kỳ trước.
- **Đề xuất:** Để cải thiện hiệu quả cho tháng tới, bạn nên điều chỉnh chiến lược từ việc tập trung vào số lượng giờ học sang ưu tiên củng cố và kiểm tra lại kiến thức ở những phần còn yếu. Hãy dành thời gian ôn tập kỹ trước khi làm lại bài kiểm tra kiến thức cho cột mốc yếu nhất, đồng thời duy trì đà tăng trưởng thời lượng học lên tối thiểu 1762 phút.

### Phiếu Chấm Điểm (1–5)
| Tầng | Tiêu chí trọng tâm | Điểm (1–5) | Lỗi sư phạm nghiêm trọng (nếu có) |
|---|---|---|---|
| Tầng 1 | Cột mốc (B1.1–B1.4) | ___ | |
| Tầng 2 | Nhiệm vụ, Học liệu & Lịch (B2.1–B2.6) | ___ | |
| Tầng 3 | Kiểm chứng Kiến thức (B3.1–B3.4) | ___ | |
| Tầng 4 | Phản tư Tuần (B4.1–B4.4) | ___ | |
| Tầng 5 | Phản tư Tháng (B5.1–B5.4) | ___ | |

---

## EVAL-04

### 1. Mục tiêu & Ràng buộc Đầu vào
- **Tiêu đề:** Suy luận Nhân quả (Causal Inference) & Thống kê Ứng dụng cho Khoa học Dữ liệu
- **Mô tả:** Làm chủ khung Potential Outcomes (Rubin), đồ thị nhân quả DAG (Confounder, Collider, Mediator, Backdoor Criterion), Randomized Experiments & A/B testing nâng cao, Propensity Score Matching/IPW, Difference-in-Differences (DiD) và Instrumental Variables trong 6 tuần.
- **Trình độ:** INTERMEDIATE | **Thời hạn:** 2026-12-14 → 2027-01-25 | **Phiên tối ưu:** 60 phút

### 2. Tầng 1 — Cột mốc (Milestones)
- **#1 Khung Potential Outcomes (Rubin) và Giả định Định danh** (360 phút) — Outcomes: Phân biệt tương quan và nhân quả qua biểu thức ATE; Chứng minh vai trò Ignorability, Positivity và SUTVA; Nhận diện selection bias trong dữ liệu quan sát
- **#2 Đồ thị Nhân quả DAG, Collider Bias và Backdoor Criterion** (390 phút) — Outcomes: Phân biệt Confounder, Mediator và Collider trên đồ thị; Áp dụng quy tắc d-separation và Backdoor Criterion; Vẽ DAG và tìm tập biến điều chỉnh hợp lệ
- **#3 Thử nghiệm Ngẫu nhiên và A/B Testing Nâng cao** (360 phút) — Outcomes: Giải thích cơ chế ngẫu nhiên hóa triệt tiêu selection bias; Áp dụng kỹ thuật CUPED giảm phương sai ước lượng; Phát hiện vi phạm SUTVA và hiệu ứng không đồng nhất
- **#4 Propensity Score Matching, IPW và Doubly Robust** (390 phút) — Outcomes: Kiểm tra Positivity và độ chồng lấp điểm xu hướng; Ước lượng ATE/ATT bằng Matching và Inverse Probability Weighting; Cài đặt bộ ước lượng Doubly Robust trong Python
- **#5 Difference-in-Differences (DiD) và Kiểm định Parallel Trends** (390 phút) — Outcomes: Thiết lập mô hình DiD và điều kiện Parallel Trends; Thực hiện kiểm định tiền xu hướng bằng Event Study; Nhận diện sai lệch từ Two-Way Fixed Effects (TWFE)
- **#6 Biến Công cụ (IV) và Case Study Nhân quả Tổng hợp** (390 phút) — Outcomes: Chứng minh giả định Relevance, Exclusion và Monotonicity (LATE); Ước lượng tác động nhân quả bằng hồi quy 2SLS; Thiết kế phân tích nhân quả từ DAG đến IPW/DiD

### 3. Tầng 2 — Nhiệm vụ & Học liệu mẫu (Tasks & Resources)
- `[THEORY]` **Khung Potential Outcomes (Rubin) và Biểu thức ATE** (90 phút, ngày `2026-12-15`) — Tiêu chí: Viết lại được biểu thức phân rã sự khác biệt giữa kỳ vọng quan sát E[Y|A=1] - E[Y|A=0] và ATE = E[Y^1 - Y^0], chỉ rõ thành phần selection bias. | Học liệu: #knowledge-source-01a25586-635e-731f-8dde-dca844568b6e
- `[THEORY]` **Ba Giả định Định danh: Ignorability, Positivity và SUTVA** (90 phút, ngày `2026-12-15`) — Tiêu chí: Trình bày hoàn chỉnh các bước chứng minh định danh ATE từ E[Y^1 - Y^0] sang E_L[E[Y|A=1,L] - E[Y|A=0,L]] và giải thích ý nghĩa từng giả định. | Học liệu: #knowledge-source-01a25586-635e-731f-8dde-dca844568b6e
- `[PRACTICE]` **Phân tích Selection Bias trên Dữ liệu Quan sát bằng Python** (90 phút, ngày `2026-12-17`) — Tiêu chí: Hoàn thành notebook Python mô phỏng 2 kịch bản (vi phạm Ignorability và vi phạm Positivity), tính toán và giải thích độ lệch giữa chênh lệch thô và ATE thực. | Học liệu: #knowledge-source-01a25586-635e-731f-8dde-dca844568b6e
- `[REVIEW]` **Tổng hợp & Chứng minh Giả định Định danh ATE** (90 phút, ngày `2026-12-19`) — Tiêu chí: Chứng minh chính xác ba giả định định danh ATE trên bài tập lý thuyết tổng hợp và chỉ ra đúng nguồn gốc selection bias trong ít nhất 3 tình huống dữ liệu quan sát. | Học liệu: #knowledge-source-01a25586-635e-731f-8dde-dca844568b6e
- `[THEORY]` **Lý thuyết Đồ thị Nhân quả DAG: Confounder, Mediator và Collider** (75 phút, ngày `2026-12-19`) — Tiêu chí: Vẽ và phân loại đúng 3 cấu trúc cơ bản (Chain, Fork, Inverted Fork) kèm giải thích bằng lời về tác động của việc điều chỉnh từng loại biến. | Học liệu: #knowledge-source-01a25586-635e-731f-8dde-dca844568b6e
- `[THEORY]` **Quy tắc d-separation và Tiêu chuẩn Backdoor Criterion** (75 phút, ngày `2026-12-22`) — Tiêu chí: Chứng minh được một đường dẫn bị chặn hay mở theo d-separation và liệt kê đúng tập biến thỏa mãn Backdoor Criterion trên 2 DAG mẫu. | Học liệu: #knowledge-source-01a25586-635e-731f-8dde-dca844568b6e
- `[PRACTICE]` **Thực hành vẽ DAG và chọn tập biến điều chỉnh trên dữ liệu quan sát** (90 phút, ngày `2026-12-24`) — Tiêu chí: Hoàn thành việc vẽ DAG và xác định tập biến kiểm soát cho 3 bài toán dữ liệu quan sát, chỉ rõ biến nào không được phép đưa vào mô hình. | Học liệu: #knowledge-source-01a25586-635e-731f-8dde-dca844568b6e
- `[REVIEW]` **Ôn tập bẫy Collider Bias và kiểm tra chéo d-separation** (60 phút, ngày `2026-12-26`) — Tiêu chí: Trả lời đúng tối thiểu 90% bộ câu hỏi tình huống nhận diện Confounder vs Collider và giải thích lý do cho từng trường hợp. | Học liệu: #knowledge-source-01a25586-635e-731f-8dde-dca844568b6e

### 4. Tầng 3 — Kiểm chứng Kiến thức (Prove Mode)
- **q1 (CONCEPTUAL):** Bằng lời của bạn, hãy giải thích vì sao trong dữ liệu quan sát, hiệu số giữa trung bình nhóm được can thiệp và nhóm đối chứng lại không đồng nhất với hiệu ứng nhân quả trung bình (ATE)? Giả định Conditional Ignorability đóng vai trò gì để giải quyết khoảng cách này?
- **q2 (EXAMPLE):** Hãy nêu một ví dụ cụ thể về trường hợp vi phạm giả định Positivity hoặc SUTVA trong thực tế, chỉ ra hậu quả đối với việc ước lượng ATE và cách khắc phục (hoặc kiểm tra) lỗi này.
- **q3 (APPLICATION):** Giả sử công ty bạn muốn đánh giá tác động của một khóa đào tạo kỹ năng tự nguyện đến năng suất làm việc của nhân viên bằng dữ liệu quan sát. Nếu chỉ so sánh năng suất trung bình giữa nhóm tham gia và nhóm không tham gia, kết quả sẽ gặp vấn đề gì? Bạn cần kiểm tra và đảm bảo những điều kiện nào để có thể ước lượng ATE đáng tin cậy?
- **Đối chứng chấm điểm:** Bài chuẩn đạt `PASSED` (100/100) vs Bài hời hợt/sai đạt `NEEDS_REVIEW` (41/100).

### 5. Tầng 4 — Phản tư Tuần (Weekly Review)
- **Tuần 1 — Điểm mạnh:** Tuần vừa qua bạn đã có một bước tiến rất tích cực! Bạn hoàn thành 374 phút học trên tổng số 450 phút dự kiến với 5 phiên học và 5/6 nhiệm vụ, đạt tỷ lệ bám sát kế hoạch 83.3%. So với 280 phút của tuần trước, thời lượng học của bạn đã tăng 33.6% và không có nhiệm vụ nào bị quá hạn. Mức độ thành thạo trung bình đạt 100.0% ở cả 4 khái niệm, cùng với 1 bài kiểm tra kiến thức đạt 100.0 điểm. Đặc biệt, thật tuyệt vời khi bạn đã tự vẽ được DAG để phân biệt rõ confounder và collider trong bài toán retention khách hàng.
- **Tuần 1 — Nút thắt:** Hiện tại tuần học của bạn không có điểm nghẽn nổi bật nào và cũng không có nhiệm vụ tồn đọng quá hạn. Chỉ có một điểm nhỏ là dữ liệu về tỷ lệ thực hiện các hành động tiếp theo hiện chưa có nên chưa thể đánh giá khía cạnh này, và bạn cũng chưa ghi nhận thêm khó khăn nào trong phần phản tư.
- **Tuần 1 — Đề xuất:** Để tiếp tục phát huy đà tăng trưởng tích cực này, bạn hãy đặt mục tiêu học tối thiểu 411 phút trong tuần tới, đồng thời duy trì nhịp độ hoàn thành nhiệm vụ đúng hạn và cân bằng giữa lý thuyết, thực hành và ôn tập như tuần vừa qua.
- **Tuần 2 — Điểm mạnh:** Bạn đã hoàn thành 6 phiên học (450 phút / 450 phút kế hoạch).
- **Tuần 2 — Nút thắt:** Hiện tại, hệ thống ghi nhận tuần qua bạn không có điểm nghẽn nổi bật nào. Bạn cũng chưa chia sẻ thêm khó khăn nào trong phần phản tư tuần này. Tuy nhiên, nếu nhìn vào cơ cấu thời gian, phần lớn thời lượng đang tập trung vào lý thuyết (300 phút) so với thực hành (75 phút) và ôn tập (75 phút), nên bạn có thể để ý cân đối thêm nếu cần thiết ở các tuần sau để giữ vững phong độ hiện tại.
- **Tuần 2 — Đề xuất:** Để tiếp tục phát huy đà học tập tích cực này, bạn hãy đặt mục tiêu giữ vững nhịp học tối thiểu 450 phút trong kỳ tới, duy trì thói quen hoàn thành đúng hạn các khung giờ cố định và cân nhắc dành thêm thời gian cho các bài tập thực hành hoặc ôn tập khi phù hợp.

### 6. Tầng 5 — Phản tư Tháng (Monthly Review)
- **Điểm mạnh:** Tháng vừa qua bạn đã có một hành trình học tập rất ấn tượng và ổn định. Bạn hoàn thành 1647 phút học (tăng 33.4% so với mức 1235 phút của kỳ trước) và đạt tỷ lệ bám sát kế hoạch 90.9% với 20/22 nhiệm vụ hoàn thành, không có nhiệm vụ nào bị quá hạn. Đặc biệt, bạn giữ vững cam kết đánh giá hàng tuần ở mức 100.0% qua 2 lần tổng kết, vượt qua bài kiểm tra kiến thức với điểm trung bình 100.0 và duy trì mức độ thành thạo trung bình 100.0% trên cả 4 khái niệm.
- **Nút thắt:** Hiện tại tháng này không có điểm nghẽn nổi bật nào cản trở tiến độ của bạn. Tuy nhiên, tổng thời lượng 1647 phút vẫn còn cách một chút so với mục tiêu 1800 phút đề ra ban đầu. Ngoài ra, hệ thống ghi nhận dữ liệu về tỷ lệ thực hiện các hành động từ kỳ trước hiện đang trống nên chưa thể đánh giá khía cạnh này.
- **Đề xuất:** Để duy trì đà tăng trưởng tích cực và chinh phục trọn vẹn mục tiêu 1800 phút trong tháng tới, bạn hãy tiếp tục giữ nhịp độ học đều đặn như hiện tại, đồng thời phân bổ thêm một chút thời gian cho các buổi học thực hành hoặc ôn tập để lấp đầy khoảng trống còn thiếu so với kế hoạch.

### Phiếu Chấm Điểm (1–5)
| Tầng | Tiêu chí trọng tâm | Điểm (1–5) | Lỗi sư phạm nghiêm trọng (nếu có) |
|---|---|---|---|
| Tầng 1 | Cột mốc (B1.1–B1.4) | ___ | |
| Tầng 2 | Nhiệm vụ, Học liệu & Lịch (B2.1–B2.6) | ___ | |
| Tầng 3 | Kiểm chứng Kiến thức (B3.1–B3.4) | ___ | |
| Tầng 4 | Phản tư Tuần (B4.1–B4.4) | ___ | |
| Tầng 5 | Phản tư Tháng (B5.1–B5.4) | ___ | |

---

## EVAL-05

### 1. Mục tiêu & Ràng buộc Đầu vào
- **Tiêu đề:** Lộ trình chinh phục Tiếng Nhật JLPT N3 từ nền tảng N4 trong 16 tuần
- **Mô tả:** Học có hệ thống toàn bộ kiến thức JLPT N3 trong 16 tuần tận dụng khung giờ đi làm (commuter slots) với phiên tập trung 25 phút: mở rộng 350 Kanji N3 & 1200 từ vựng theo chủ đề, 120 cấu trúc ngữ pháp N3 (phân biệt mẫu dễ nhầm như わけではない/はずがない, うちに/間に), kỹ năng đọc hiểu trung-trường văn (Dokkai), luyện nghe phản xạ Choukai và tổng ôn đề thi thử chuẩn thời gian.
- **Trình độ:** BEGINNER | **Thời hạn:** 2026-12-14 → 2027-04-05 | **Phiên tối ưu:** 25 phút

### 2. Tầng 1 — Cột mốc (Milestones)
- **#1 Ôn tập nền tảng N4 và thiết lập hệ thống SRS** (390 phút) — Outcomes: Ôn chắc 300 Kanji và ngữ pháp N4 cốt lõi; Thiết lập bộ thẻ SRS cho khung 25 phút
- **#2 Khởi động 100 Kanji và 300 Từ vựng N3 thiết yếu** (330 phút) — Outcomes: Nhận diện và đọc đúng 100 Kanji N3 đầu tiên; Ghi nhớ 300 từ vựng thông dụng theo ngữ cảnh
- **#3 Mở rộng 125 Kanji và Từ vựng chủ đề Đời sống** (450 phút) — Outcomes: Thuộc 125 Kanji N3 tiếp theo và từ ghép; Vận dụng 300 từ vựng chủ đề đời sống
- **#4 Mở rộng 125 Kanji và Từ vựng Công việc, Xã hội** (450 phút) — Outcomes: Nắm vững thêm 125 Kanji N3 chủ đề công việc; Ghi nhớ 300 từ vựng về xã hội, giao tiếp
- **#5 Hoàn thành 350 Kanji N3 và Từ vựng Trừu tượng** (420 phút) — Outcomes: Tổng hợp đủ 350 Kanji N3 theo bộ thủ; Phân biệt 300 phó từ, từ láy và từ trừu tượng
- **#6 Ngữ pháp N3 nhóm Thời gian, Nguyên nhân và Điều kiện** (450 phút) — Outcomes: Sử dụng đúng mẫu câu chỉ thời điểm, khoảng thời gian; Phân biệt mẫu chỉ nguyên nhân và giả định N3
- **#7 Ngữ pháp N3 nhóm Suy đoán, Truyền đạt và Bị động** (450 phút) — Outcomes: Chia đúng thể bị động, sai khiến trong câu N3; Vận dụng chính xác các mẫu suy đoán và truyền đạt
- **#8 Phân biệt 35 mẫu dễ nhầm và Kính ngữ N3** (420 phút) — Outcomes: Phân biệt rõ わけではない với はずがない, うちに với 間に; Sử dụng đúng Tôn kính ngữ và Khiêm nhường ngữ N3
- **#9 Chiến thuật Đọc hiểu Đoạn ngắn và Trung văn N3** (420 phút) — Outcomes: Phân tích cấu trúc câu dài và mệnh đề bổ nghĩa; Giải đúng dạng câu hỏi lý do và ý tác giả
- **#10 Luyện Đọc hiểu Trường văn và Tìm kiếm thông tin** (420 phút) — Outcomes: Áp dụng kỹ thuật đọc lướt tìm ý chính trường văn; Xử lý nhanh bài tìm kiếm thông tin trong 5 phút
- **#11 Luyện Nghe hiểu Choukai theo 5 dạng bài N3** (420 phút) — Outcomes: Nắm bắt từ khóa trong hội thoại tốc độ tự nhiên; Thành thạo kỹ thuật ghi chú nhanh ở Mondai 1-5
- **#12 Giải đề thi thử Kiến thức ngôn ngữ và Đọc hiểu** (510 phút) — Outcomes: Phân bổ hợp lý 30 phút Mojigoi và 70 phút Dokkai; Khắc phục lỗi sai lặp lại qua nhật ký ôn tập
- **#13 Tổng ôn toàn diện và Thi thử Full Test N3** (630 phút) — Outcomes: Hoàn thành ít nhất 3 đề Full Test đúng giờ; Duy trì ổn định cả 3 phần không bị điểm liệt

### 3. Tầng 2 — Nhiệm vụ & Học liệu mẫu (Tasks & Resources)
- `[THEORY]` **Hệ thống hóa 300 Kanji N4 và nguyên lý SRS khung 25 phút** (60 phút, ngày `2026-12-14`) — Tiêu chí: Phân loại xong 300 Kanji N4 theo mức độ nhớ và xác định được thông số thẻ SRS (số thẻ mới/ngày, khoảng lặp lại) cho phiên 25 phút. | Học liệu: https://realpython.com/defining-your-own-python-function/
- `[PRACTICE]` **Thiết lập và nạp bộ thẻ SRS 300 Kanji & Từ vựng N4** (90 phút, ngày `2026-12-15`) — Tiêu chí: Hoàn tất thiết lập bộ thẻ 300 Kanji N4 trên ứng dụng SRS và chạy thử thành công 2 phiên ôn tập 25 phút. | Học liệu: https://realpython.com/defining-your-own-python-function/
- `[THEORY]` **Ôn tập trọng tâm ngữ pháp Minna no Nihongo N4** (90 phút, ngày `2026-12-16`) — Tiêu chí: Tóm tắt được bảng đối chiếu các mẫu ngữ pháp N4 hay nhầm lẫn và đặt đúng ít nhất 1 câu ví dụ cho mỗi nhóm. | Học liệu: https://realpython.com/defining-your-own-python-function/
- `[PRACTICE]` **Thực hành bài tập tổng hợp Kanji, Từ vựng và Ngữ pháp N4** (90 phút, ngày `2026-12-18`) — Tiêu chí: Hoàn thành tối thiểu 60 câu hỏi tổng hợp N4 (Kanji, từ vựng, ngữ pháp) và ghi chú lại các lỗi sai vào bộ thẻ SRS. | Học liệu: https://realpython.com/defining-your-own-python-function/
- `[REVIEW]` **Kiểm tra tổng hợp nền tảng N4 và tinh chỉnh lịch SRS** (60 phút, ngày `2026-12-19`) — Tiêu chí: Đạt tối thiểu 85% điểm bài kiểm tra tổng hợp kiến thức N4 và chốt lịch ôn SRS hàng ngày cho tuần kế tiếp. | Học liệu: https://realpython.com/defining-your-own-python-function/
- `[THEORY]` **Nạp lý thuyết 100 Kanji N3 và 150 từ vựng thiết yếu đầu tiên** (90 phút, ngày `2026-12-19`) — Tiêu chí: Hoàn thành ghi chú và đưa đủ 100 Kanji cùng 150 từ vựng vào hệ thống SRS.
- `[PRACTICE]` **Thực hành đọc Kanji và nạp 150 từ vựng theo ngữ cảnh** (90 phút, ngày `2026-12-22`) — Tiêu chí: Đọc đúng ít nhất 80% từ ghép chứa 100 Kanji và hoàn thành nạp 150 từ vựng còn lại vào SRS.
- `[REVIEW]` **Ôn tập SRS củng cố 100 Kanji và 300 từ vựng N3** (90 phút, ngày `2026-12-23`) — Tiêu chí: Hoàn thành hàng đợi ôn tập SRS với tỷ lệ nhớ chính xác đạt từ 80% trở lên. | Học liệu: https://realpython.com/defining-your-own-python-function/

### 4. Tầng 3 — Kiểm chứng Kiến thức (Prove Mode)
- **q1 (CONCEPTUAL):** Bạn hãy giải thích bằng lời của mình bản chất của phương pháp lặp lại ngắt quãng (SRS) và lý do tại sao nên phân bổ việc ôn 300 Kanji N4 vào khung thời gian 25 phút thay vì học dồn một lần?
- **q2 (EXAMPLE):** Hãy nêu một ví dụ cụ thể về lỗi sai hoặc sự nhầm lẫn thường gặp trong ngữ pháp Minna no Nihongo N4 (hoặc khi dùng Kanji N4) và chỉ ra cách bạn phân biệt để dùng cho đúng.
- **q3 (APPLICATION):** Giả sử khi làm bài kiểm tra tổng hợp kiến thức N4, bạn chỉ đạt 70% (chưa đạt ngưỡng 85%) do thường xuyên quên cách đọc của một nhóm Kanji ít gặp. Bạn sẽ tinh chỉnh bộ thẻ và lịch ôn SRS trong khung 25 phút như thế nào để khắc phục?
- **Đối chứng chấm điểm:** Bài chuẩn đạt `PASSED` (96/100) vs Bài hời hợt/sai đạt `NEEDS_REVIEW` (36/100).

### 5. Tầng 4 — Phản tư Tuần (Weekly Review)
- **Tuần 1 — Điểm mạnh:** Bạn đã hoàn thành 4 phiên học (357 phút / 420 phút kế hoạch).
- **Tuần 1 — Nút thắt:** Hiện tại tuần học của bạn không có điểm nghẽn nổi bật nào. Tuy nhiên, vẫn còn 1 nhiệm vụ chưa hoàn thành trong kế hoạch và chưa có nhiệm vụ ôn tập nào được thực hiện. Ngoài ra, dữ liệu về tỷ lệ thực hiện cam kết từ kỳ trước đang bị thiếu, và phần chia sẻ về khó khăn của bạn cũng đang để trống nên mình chưa thể ghi nhận thêm trở ngại cụ thể nào nếu có.
- **Tuần 1 — Đề xuất:** Học tối thiểu 393 phút trong kỳ tới.
- **Tuần 2 — Điểm mạnh:** Bạn đã hoàn thành 5 phiên học (386 phút / 420 phút kế hoạch).
- **Tuần 2 — Nút thắt:** Tỷ lệ tuân thủ kế hoạch đạt 100.0%.
- **Tuần 2 — Đề xuất:** Để tiếp tục giữ vững phong độ và hoàn thành mục tiêu tuần mới, bạn hãy phân bổ thời gian học đều đặn hơn trong tuần tới để đạt tối thiểu 420 phút theo kế hoạch. Bên cạnh đó, hãy duy trì thói quen hoàn thành đầy đủ các nhiệm vụ đã đặt ra.

### 6. Tầng 5 — Phản tư Tháng (Monthly Review)
- **Điểm mạnh:** Tháng vừa qua bạn đã duy trì được nhịp học rất ổn định với 1487 phút học, tăng 22.0% so với kỳ trước (1219 phút) và hoàn thành 18/20 nhiệm vụ (tỷ lệ tuân thủ đạt 90.0%, không có nhiệm vụ nào bị quá hạn). Việc tận dụng các khung giờ ngắn gọn nhẹ khi di chuyển đã giúp bạn giữ vững đà học mà không bị áp lực. Bên cạnh đó, kết quả kiểm tra kiến thức cột mốc cũng rất ấn tượng với 1 bài đạt điểm trung bình 96.0, đưa mức độ thành thạo trung bình của 4 khái niệm lên 96.1%.
- **Nút thắt:** Tháng này không có điểm nghẽn nổi bật nào cản trở tiến độ chung của bạn. Tuy nhiên, mức độ giữ thói quen nhìn lại hàng tuần mới đạt 50.0% (2 lần trong tháng), và hệ thống hiện chưa có dữ liệu về tỷ lệ thực hiện các hành động điều chỉnh từ những tuần trước. Ngoài ra, dù tất cả các khái niệm đều đã đạt mức thành thạo, 'Phương pháp SRS' vẫn là phần có điểm thấp nhất trong nhóm này và có thể củng cố thêm.
- **Đề xuất:** Để tiếp tục đà tăng trưởng trong tháng tới, bạn hãy giữ vững chiến lược chia nhỏ thời gian học vào các khung giờ linh hoạt nhằm hướng tới mục tiêu tối thiểu 1636 phút. Đồng thời, hãy dành vài phút cố định mỗi cuối tuần để nhìn lại tiến độ, giúp tăng tỷ lệ giữ cam kết hàng tuần lên cao hơn mức 50.0% hiện tại và có đủ dữ liệu theo dõi hành động.

### Phiếu Chấm Điểm (1–5)
| Tầng | Tiêu chí trọng tâm | Điểm (1–5) | Lỗi sư phạm nghiêm trọng (nếu có) |
|---|---|---|---|
| Tầng 1 | Cột mốc (B1.1–B1.4) | ___ | |
| Tầng 2 | Nhiệm vụ, Học liệu & Lịch (B2.1–B2.6) | ___ | |
| Tầng 3 | Kiểm chứng Kiến thức (B3.1–B3.4) | ___ | |
| Tầng 4 | Phản tư Tuần (B4.1–B4.4) | ___ | |
| Tầng 5 | Phản tư Tháng (B5.1–B5.4) | ___ | |

---

## EVAL-06

### 1. Mục tiêu & Ràng buộc Đầu vào
- **Tiêu đề:** Cloud Kubernetes Security Hardening: RBAC, Pod Security, NetworkPolicy & Runtime Defense
- **Mô tả:** Harden a production Kubernetes cluster in 6 weeks: least-privilege RBAC and Workload Identity, Pod Security Standards (Restricted profile), default-deny NetworkPolicies, container supply-chain signing with Cosign/Kyverno, and runtime anomaly detection with Falco.
- **Trình độ:** INTERMEDIATE | **Thời hạn:** 2026-12-14 → 2027-01-25 | **Phiên tối ưu:** 60 phút

### 2. Tầng 1 — Cột mốc (Milestones)
- **#1 Thiết lập Lab kind, Kiểm toán kube-bench & RBAC Least-Privilege** (390 phút) — Outcomes: Chạy kube-bench xác định lỗ hổng cấu hình cluster; Loại bỏ cluster-admin và thiết lập RBAC tối thiểu; Cấu hình Workload Identity và ServiceAccount an toàn
- **#2 Pod Security Standards (Restricted) & Chặn Leo thang Đặc quyền** (390 phút) — Outcomes: Kích hoạt Pod Security Standards chế độ enforce restricted; Cấu hình runAsNonRoot, seccompProfile và drop ALL capabilities; Tái hiện và chặn container escape trên cluster
- **#3 Cô lập Mạng với Default-Deny NetworkPolicy & Cilium L7** (390 phút) — Outcomes: Áp dụng default-deny Ingress và Egress theo namespace; Viết chính sách Cilium L7 cho HTTP và DNS; Kiểm thử chặn di chuyển ngang giữa các pod
- **#4 Ký Container Image với Cosign & Admission Control bằng Kyverno** (390 phút) — Outcomes: Ký container image bằng Cosign keyless OIDC; Viết Kyverno ClusterPolicy xác minh chữ ký image; Chặn triển khai image chưa ký trên cluster
- **#5 Phát hiện Xâm nhập Runtime với Falco Rules** (390 phút) — Outcomes: Cài đặt Falco trên cluster kind bằng Helm; Viết Falco rule phát hiện mở shell trái phép; Phân tích cảnh báo runtime từ kịch bản tấn công
- **#6 Dự án Tổng hợp: Attack-Defend & Đạt chuẩn CIS Benchmark >= 90%** (420 phút) — Outcomes: Tích hợp RBAC, PSS, NetworkPolicy, Kyverno và Falco; Diễn tập tấn công và xác minh lớp phòng thủ; Chạy kube-bench đạt điểm CIS Benchmark từ 90%

### 3. Tầng 2 — Nhiệm vụ & Học liệu mẫu (Tasks & Resources)
- `[THEORY]` **Nắm vững CIS Benchmark, RBAC và Workload Identity** (60 phút, ngày `2026-12-14`) — Tiêu chí: Lập bảng so sánh Role/ClusterRole, ghi chú 3 nhóm kiểm tra chính của kube-bench và viết manifest YAML mẫu tắt automountServiceAccountToken. | Học liệu: #knowledge-source-01a25907-d3bc-73ea-a391-c8b6c1be1c0d, https://kubernetes.io/docs/concepts/overview/
- `[PRACTICE]` **Dựng Cluster kind và Chạy Kiểm toán kube-bench** (90 phút, ngày `2026-12-14`) — Tiêu chí: Khởi tạo thành công cluster kind cục bộ, chạy kube-bench và xuất báo cáo danh sách các mục FAIL/WARN cần khắc phục. | Học liệu: #knowledge-source-01a25907-d3bc-73ea-a391-c8b6c1be1c0d
- `[PRACTICE]` **Siết chặt RBAC và Cấu hình ServiceAccount / Workload Identity** (90 phút, ngày `2026-12-16`) — Tiêu chí: Xóa bỏ các ClusterRoleBinding cluster-admin thừa, tạo Role/RoleBinding tối thiểu cho namespace và áp dụng ServiceAccount tắt automountServiceAccountToken. | Học liệu: #knowledge-source-01a25907-d3bc-73ea-a391-c8b6c1be1c0d, https://kubernetes.io/docs/concepts/overview/
- `[REVIEW]` **Ôn tập và Kiểm tra chéo Cấu hình RBAC & kube-bench** (60 phút, ngày `2026-12-19`) — Tiêu chí: Chạy lệnh kubectl auth can-i để xác minh quyền tối thiểu của ServiceAccount và đối chiếu kết quả kube-bench trước/sau khi siết quyền. | Học liệu: #knowledge-source-01a25907-d3bc-73ea-a391-c8b6c1be1c0d
- `[PROJECT]` **Thực hành Attack-Defend: Kiểm thử Leo thang Đặc quyền RBAC trên kind** (90 phút, ngày `2026-12-19`) — Tiêu chí: Thực hiện kịch bản giả lập pod dùng ServiceAccount mặc định cố truy cập API nhạy cảm, xác minh bị từ chối và lưu lại log kiểm thử. | Học liệu: #knowledge-source-01a25907-d3bc-73ea-a391-c8b6c1be1c0d, https://kubernetes.io/docs/concepts/overview/
- `[THEORY]` **Nền tảng Pod Security Standards (Restricted), Seccomp & Capabilities** (60 phút, ngày `2026-12-19`) — Tiêu chí: Liệt kê được đầy đủ các trường SecurityContext bắt buộc cho hồ sơ Restricted (runAsNonRoot, allowPrivilegeEscalation, seccompProfile, capabilities.drop). | Học liệu: #knowledge-source-01a25907-d3bc-73ea-a391-c8b6c1be1c0d
- `[PRACTICE]` **Kích hoạt Pod Security Admission chế độ enforce restricted trên Namespace** (90 phút, ngày `2026-12-21`) — Tiêu chí: Namespace mục tiêu được gắn nhãn enforce=restricted và API Server từ chối triển khai một pod chạy privileged: true với thông báo lỗi PSA. | Học liệu: #knowledge-source-01a25907-d3bc-73ea-a391-c8b6c1be1c0d
- `[PRACTICE]` **Cấu hình SecurityContext chuẩn Restricted (runAsNonRoot, seccompProfile, drop ALL)** (90 phút, ngày `2026-12-21`) — Tiêu chí: Deployment mẫu được triển khai thành công (Running) trong namespace enforce=restricted mà không phát sinh cảnh báo hay lỗi vi phạm PSS. | Học liệu: #knowledge-source-01a25907-d3bc-73ea-a391-c8b6c1be1c0d

### 4. Tầng 3 — Kiểm chứng Kiến thức (Prove Mode)
- **q1 (CONCEPTUAL):** Theo bạn, nguyên tắc quyền tối thiểu (least-privilege) trong Kubernetes RBAC có bản chất là gì và tại sao việc giữ lại các binding `cluster-admin` hoặc bỏ qua bước kiểm tra quyền lại tạo ra rủi ro bảo mật lớn?
- **q2 (EXAMPLE):** Hãy nêu một lỗi sai thường gặp khi cấu hình ServiceAccount hoặc Workload Identity cho ứng dụng chạy trên Kubernetes và trình bày cách khắc phục cụ thể để đảm bảo an toàn.
- **q3 (APPLICATION):** Giả sử bạn chạy `kube-bench` trên cluster `kind` và nhận được nhiều cảnh báo FAIL liên quan đến cấu hình bảo mật và RBAC. Bạn sẽ thực hiện các bước nào để xử lý các lỗ hổng này mà vẫn đảm bảo các workload hiện tại không bị gián đoạn?
- **Đối chứng chấm điểm:** Bài chuẩn đạt `PASSED` (100/100) vs Bài hời hợt/sai đạt `NEEDS_REVIEW` (0/100).

### 5. Tầng 4 — Phản tư Tuần (Weekly Review)
- **Tuần 1 — Điểm mạnh:** Tuần vừa qua bạn đã có một bước tiến rất đáng khích lệ khi hoàn thành 382 phút học tập qua 5 phiên học và 5 nhiệm vụ (trên kế hoạch 450 phút và 6 nhiệm vụ), đạt tỷ lệ bám sát kế hoạch 83.3%. Thời lượng học của bạn đã tăng 11.0% so với tuần trước (344 phút), cho thấy xu hướng học tập đang đi lên tích cực. Đặc biệt, bạn không để tồn đọng nhiệm vụ quá hạn nào và đã hoàn thành tốt các bài thực hành về RBAC và Pod Security.
- **Tuần 1 — Nút thắt:** Tỷ lệ tuân thủ kế hoạch đạt 83.3%.
- **Tuần 1 — Đề xuất:** Để củng cố kiến thức và duy trì đà tăng trưởng cho tuần tới, bạn hãy ưu tiên hoàn thành 1 buổi ôn tập bù cho cột mốc kiểm tra kiến thức chưa đạt, đặc biệt rà soát lại phần NetworkPolicy và cổng DNS egress 53. Bên cạnh đó, hãy đặt mục tiêu học tối thiểu 420 phút trong tuần tiếp theo để tiếp tục giữ vững nhịp độ tích cực này.
- **Tuần 2 — Điểm mạnh:** Bạn đã hoàn thành 6 phiên học (418 phút / 450 phút kế hoạch).
- **Tuần 2 — Nút thắt:** Tỷ lệ tuân thủ kế hoạch đạt 100.0%.
- **Tuần 2 — Đề xuất:** Để cải thiện mức độ thành thạo kiến thức và giữ vững nhịp độ học tập ổn định, tuần tới bạn hãy ưu tiên ôn tập lại phần kiến thức còn yếu nhất rồi thực hiện lại bài kiểm tra kiến thức để củng cố kết quả. Song song đó, bạn hãy đặt mục tiêu đạt tối thiểu 450 phút học tập trong kỳ tới để hoàn thành trọn vẹn kế hoạch đề ra.

### 6. Tầng 5 — Phản tư Tháng (Monthly Review)
- **Điểm mạnh:** Trong tháng vừa qua, bạn đã duy trì nhịp độ học tập rất tích cực với tổng thời lượng 1602 phút, tăng 11.1% so với mức 1442 phút của kỳ trước. Bạn đã hoàn thành 20 trên tổng số 23 nhiệm vụ, đạt tỷ lệ tuân thủ kế hoạch 87.0% và không để tồn đọng nhiệm vụ quá hạn nào. Việc bạn giữ được 66.7% tỷ lệ đánh giá hàng tuần (2 lần) cùng tinh thần phục hồi nhanh sau bài kiểm tra chưa đạt là những tín hiệu rất đáng khích lệ.
- **Nút thắt:** Điểm nghẽn chính hiện tại là mức độ thành thạo kiến thức còn thấp, với mức thành thạo trung bình đang ở 0.0% và cả 4 khái niệm đều đang ở mức Mới bắt đầu. Trong tháng có 1 bài kiểm tra kiến thức được thực hiện nhưng chưa đạt và cần xem lại. Ngoài ra, dữ liệu về tỷ lệ thực hiện hành động cam kết hiện vẫn đang trống nên chưa thể đánh giá sâu hơn khía cạnh này.
- **Đề xuất:** Để cải thiện kết quả trong tháng tới, bạn nên điều chỉnh chiến lược theo hướng kết hợp giữa việc duy trì đà tăng thời lượng học và tập trung củng cố lại kiến thức nền tảng. Cụ thể, hãy dành thời gian ôn tập kỹ phần kiến thức ở cột mốc yếu nhất trước khi làm lại bài kiểm tra kiến thức để đạt mục tiêu 1 bài đạt, đồng thời hướng tới mốc tối thiểu 1762 phút học trong kỳ tới.

### Phiếu Chấm Điểm (1–5)
| Tầng | Tiêu chí trọng tâm | Điểm (1–5) | Lỗi sư phạm nghiêm trọng (nếu có) |
|---|---|---|---|
| Tầng 1 | Cột mốc (B1.1–B1.4) | ___ | |
| Tầng 2 | Nhiệm vụ, Học liệu & Lịch (B2.1–B2.6) | ___ | |
| Tầng 3 | Kiểm chứng Kiến thức (B3.1–B3.4) | ___ | |
| Tầng 4 | Phản tư Tuần (B4.1–B4.4) | ___ | |
| Tầng 5 | Phản tư Tháng (B5.1–B5.4) | ___ | |

---

## EVAL-07

### 1. Mục tiêu & Ràng buộc Đầu vào
- **Tiêu đề:** Executive Multi-Party Negotiation, M&A Bargaining, Crisis Media & Boardroom Speaking Sprint
- **Mô tả:** Prepare in a 2-week sprint for high-stakes C-suite communications: multi-party M&A valuation negotiation (BATNA/ZOPA, anchoring, concession pacing), cross-cultural international diplomacy, hostile crisis media Q&A training, executive storytelling & boardroom persuasion, vocal presence coaching, and three full-length simulated board defense roleplays.
- **Trình độ:** ADVANCED | **Thời hạn:** 2026-12-14 → 2026-12-28 | **Phiên tối ưu:** 45 phút

### 2. Tầng 1 — Cột mốc (Milestones)
- **#1 Khung BATNA, ZOPA & Neo giá Đa bên** (120 phút) — Outcomes: Xác định BATNA và ZOPA cho các bên liên quan; Viết kịch bản neo giá mở đầu và nhượng bộ
- **#2 Thực chiến Kịch bản Đàm phán & Nhượng bộ** (120 phút) — Outcomes: Thực hành nhượng bộ có điều kiện qua kịch bản mẫu; Tự đánh giá video về kiểm soát nhịp độ đàm phán
- **#3 Kể chuyện Điều hành & Thuyết phục Hội đồng** (120 phút) — Outcomes: Xây dựng cấu trúc thông điệp cốt lõi cho hội đồng; Luyện trình bày súc tích kết hợp điều tiết giọng nói
- **#4 Diễn tập Phản biện Gay gắt & Khủng hoảng** (120 phút) — Outcomes: Áp dụng kỹ thuật cầu nối trước câu hỏi gay gắt; Phản biện nhanh dưới 60 giây trước các chất vấn
- **#5 Diễn tập Toàn phần Bảo vệ Trước Hội đồng** (90 phút) — Outcomes: Tích hợp BATNA, kể chuyện và phản biện khi diễn tập; Tự đánh giá video và tinh chỉnh kịch bản cuối

### 3. Tầng 2 — Nhiệm vụ & Học liệu mẫu (Tasks & Resources)
- `[THEORY]` **Lập bản đồ BATNA và ZOPA cho đàm phán đa bên** (60 phút, ngày `2026-12-14`) — Tiêu chí: Hoàn thành bảng bản đồ BATNA/ZOPA cho ít nhất 3 bên liên quan trong thương vụ mẫu kèm ngưỡng giá chấp nhận tối thiểu.
- `[PRACTICE]` **Soạn kịch bản neo giá mở đầu và nhượng bộ chiến thuật** (60 phút, ngày `2026-12-16`) — Tiêu chí: Hoàn thành kịch bản neo giá mở đầu và ma trận 3 bước nhượng bộ kèm lý do thương mại cho từng bước.
- `[PRACTICE]` **Diễn tập nhượng bộ có điều kiện qua kịch bản ép giá** (60 phút, ngày `2026-12-21`) — Tiêu chí: Hoàn tất vòng 1 diễn tập đàm phán với tối thiểu 3 lần sử dụng cấu trúc nhượng bộ có điều kiện.
- `[REVIEW]` **Ghi hình diễn tập vòng 2 & tự đánh giá kiểm soát nhịp độ** (60 phút, ngày `2026-12-25`) — Tiêu chí: Hoàn tất video diễn tập vòng 2 kèm bảng tự chấm điểm chi tiết các điểm cần tinh chỉnh về nhịp độ.
- `[THEORY]` **Xây dựng kịch bản thông điệp cốt lõi & kể chuyện điều hành** (60 phút, ngày `2026-12-18`) — Tiêu chí: Hoàn thành bản nháp kịch bản trình bày 5 phút (tối đa 600 từ) với các luận điểm sắc bén và số liệu hỗ trợ rõ ràng.
- `[PRACTICE]` **Diễn tập trình bày súc tích & điều tiết hiện diện giọng nói** (60 phút, ngày `2026-12-19`) — Tiêu chí: Ghi hình hoàn chỉnh bài thuyết trình 5 phút đạt chuẩn rõ ràng, tự tin, không nói vấp và ghi chú ít nhất 2 điểm cần tinh chỉnh.
- `[THEORY]` **Xây dựng Kịch bản Cầu nối & Khung Phản biện Khủng hoảng** (60 phút, ngày `2026-12-23`) — Tiêu chí: Hoàn thành danh sách 8 mẫu câu cầu nối và dàn ý trả lời cho 8 tình huống chất vấn trọng tâm.
- `[PRACTICE]` **Diễn tập Bấm giờ Phản biện Đối đầu & Tự đánh giá Video** (60 phút, ngày `2026-12-26`) — Tiêu chí: Trả lời trôi chảy 8 câu hỏi đối đầu dưới 60 giây/câu qua video tự kiểm tra mà không bị lạc hướng.

### 4. Tầng 3 — Kiểm chứng Kiến thức (Prove Mode)
- **q1 (CONCEPTUAL):** Bằng lời của chính bạn, hãy giải thích mối liên hệ giữa BATNA của từng bên và vùng ZOPA trong một cuộc đàm phán đa bên. Điều gì xảy ra nếu các bên không tìm thấy vùng ZOPA giao nhau?
- **q2 (EXAMPLE):** Hãy nêu một lỗi sai thường gặp khi thực hiện neo giá mở đầu hoặc điều chỉnh nhịp độ nhượng bộ trong đàm phán đa bên, kèm theo ví dụ minh họa và cách khắc phục cụ thể.
- **q3 (APPLICATION):** Giả sử bạn đang đàm phán liên doanh 3 bên (công ty bạn, đối tác công nghệ và nhà phân phối). Đối tác công nghệ bất ngờ đưa ra mức neo giá chia sẻ doanh thu rất cao ngay từ đầu. Bạn sẽ vận dụng kỹ thuật neo giá đa bên và nhịp độ nhượng bộ như thế nào để kéo cuộc đàm phán về vùng ZOPA có lợi cho mình?
- **Đối chứng chấm điểm:** Bài chuẩn đạt `PASSED` (97/100) vs Bài hời hợt/sai đạt `NEEDS_REVIEW` (37/100).

### 5. Tầng 4 — Phản tư Tuần (Weekly Review)
- **Tuần 1 — Điểm mạnh:** Bạn đã hoàn thành 5 phiên học (284 phút / 315 phút kế hoạch).
- **Tuần 1 — Nút thắt:** Hiện tại không có điểm nghẽn nổi bật nào trong quá trình học của bạn. Tuy nhiên, hệ thống ghi nhận vẫn còn 1 nhiệm vụ chưa hoàn thành trong tuần (284/315 phút) và chưa có dữ liệu về tỷ lệ thực hiện cam kết từ kỳ trước cũng như chia sẻ về khó khăn trong phần phản tư của bạn. Ngoài ra, dù mức thành thạo chung rất cao, khái niệm "Neo giá đa bên" đang có mức thành thạo thấp nhất trong nhóm nên bạn có thể lưu ý thêm.
- **Tuần 1 — Đề xuất:** Để duy trì đà tăng trưởng tích cực này, tuần tới bạn hãy hướng tới mục tiêu học tối thiểu 314 phút. Bạn có thể tiếp tục áp dụng phương pháp chia nhỏ và tập trung sâu vào từng chủ đề như tuần vừa rồi, đồng thời dành thêm một chút thời gian ôn lại khái niệm "Neo giá đa bên" để đạt sự đồng đều tuyệt đối.
- **Tuần 2 — Điểm mạnh:** Bạn đã hoàn thành 6 phiên học (315 phút / 315 phút kế hoạch).
- **Tuần 2 — Nút thắt:** Trong tuần này, hệ thống ghi nhận không có điểm nghẽn nổi bật nào. Bạn không có nhiệm vụ quá hạn và tỷ lệ theo sát hành động đạt 100.0%. Phần chia sẻ về khó khăn trong tuần hiện đang để trống, cho thấy nhịp học của bạn đang diễn ra rất thuận lợi. Dù mức độ thành thạo chung rất cao, khái niệm "Neo giá đa bên" hiện vẫn là khái niệm có mức thành thạo thấp nhất trong 4 khái niệm, nên bạn có thể tiếp tục giữ thói quen ôn tập nhẹ nhàng để duy trì phong độ.
- **Tuần 2 — Đề xuất:** Để tiếp tục phát huy đà tiến bộ này trong tuần tới, bạn hãy giữ nhịp học ổn định tối thiểu 315 phút như mục tiêu đã đề xuất, kết hợp thực hành các bài tập ứng dụng và dành một chút thời gian ôn lại khái niệm "Neo giá đa bên" để kiến thức luôn vững chắc.

### 6. Tầng 5 — Phản tư Tháng (Monthly Review)
- **Điểm mạnh:** Tháng vừa qua bạn đã duy trì nhịp độ học tập rất ấn tượng với 1197 phút hoàn thành trên tổng số 1260 phút dự kiến, đạt tỷ lệ bám sát kế hoạch 95.5% và hoàn thành 21 trên 22 nhiệm vụ mà không có nhiệm vụ nào bị quá hạn. Thời lượng học của bạn cũng tăng 24.9% so với kỳ trước (từ 958 phút). Bạn đã giữ cam kết tổng kết hàng tuần ở mức 100.0% và vượt qua bài kiểm tra kiến thức cột mốc với điểm số trung bình 97.0. Nhờ sự chuẩn bị kỹ lưỡng này, mức độ thành thạo trung bình đạt 96.9% trên cả 4 khái niệm, giúp bạn tự tin hơn cho buổi thuyết trình gia hạn sắp tới.
- **Nút thắt:** Tháng này bạn không gặp điểm nghẽn nổi bật nào trong quá trình học. Tuy nhiên, hệ thống ghi nhận dữ liệu về tỷ lệ thực hiện các hành động cải thiện từ kỳ trước hiện đang bị thiếu nên chưa thể đánh giá mức độ duy trì thói quen này. Ngoài ra, dù tất cả các khái niệm đều đã đạt mức thành thạo, khái niệm 'Neo giá đa bên' hiện có mức độ thành thạo thấp nhất trong nhóm, bạn có thể lưu ý ôn lại nhẹ nhàng khi có thời gian.
- **Đề xuất:** Để tiếp tục đà tăng trưởng ổn định cho tháng tới, bạn hãy giữ vững mục tiêu học tối thiểu 1260 phút, đồng thời phân bổ một phần thời gian nhỏ để củng cố khái niệm 'Neo giá đa bên' và duy trì đều đặn thói quen tổng kết hàng tuần.

### Phiếu Chấm Điểm (1–5)
| Tầng | Tiêu chí trọng tâm | Điểm (1–5) | Lỗi sư phạm nghiêm trọng (nếu có) |
|---|---|---|---|
| Tầng 1 | Cột mốc (B1.1–B1.4) | ___ | |
| Tầng 2 | Nhiệm vụ, Học liệu & Lịch (B2.1–B2.6) | ___ | |
| Tầng 3 | Kiểm chứng Kiến thức (B3.1–B3.4) | ___ | |
| Tầng 4 | Phản tư Tuần (B4.1–B4.4) | ___ | |
| Tầng 5 | Phản tư Tháng (B5.1–B5.4) | ___ | |

---

## EVAL-08

### 1. Mục tiêu & Ràng buộc Đầu vào
- **Tiêu đề:** Behavioral Economics for Ethical Product & UX Design
- **Mô tả:** I want to learn behavioral economics and apply psychology to make better UX flows for our consumer app over the next 5 weeks, without resorting to manipulative dark patterns.
- **Trình độ:** INTERMEDIATE | **Thời hạn:** 2026-12-14 → 2027-01-18 | **Phiên tối ưu:** 45 phút

### 2. Tầng 1 — Cột mốc (Milestones)
- **#1 Hệ thống 1/2, Mô hình Nudge & Đạo đức UX** (240 phút) — Outcomes: Phân biệt System 1 và System 2 trong luồng UX.; Nhận diện 5 nhóm dark patterns phổ biến trên app.; Xây dựng bộ tiêu chí đạo đức cho sản phẩm.
- **#2 Lý thuyết Triển vọng & Thiên kiến Nhận thức** (270 phút) — Outcomes: Áp dụng Loss Aversion và Anchoring vào định giá.; Giải thích Status-Quo Bias và Hyperbolic Discounting trong UX.; Thực hiện teardown 2 luồng sản phẩm dùng thiên kiến.
- **#3 Kiến trúc Lựa chọn & Tối ưu Onboarding** (300 phút) — Outcomes: Áp dụng Smart Defaults và Framing giảm ma sát onboarding.; Thiết kế luồng nhập cuộc rõ ràng không ép buộc.; Tạo wireframe Figma cho luồng onboarding mới.
- **#4 Thiết kế Thói quen Đạo đức & Retention** (300 phút) — Outcomes: Thiết kế cơ chế nhắc nhở tôn trọng quyền tự chủ.; Khắc phục Hyperbolic Discounting bằng phần thưởng tức thì hợp lý.; Loại bỏ cơ chế gây tội lỗi khi gián đoạn streak.
- **#5 Giả thuyết A/B & Đo lường Hành vi** (270 phút) — Outcomes: Viết giả thuyết A/B gắn với cơ chế tâm lý.; Chọn chỉ số chính và guardrail metrics chống lạm dụng.; Thiết kế kế hoạch thử nghiệm cho tính năng nudge.
- **#6 Dự án Tổng hợp: Tái thiết kế Luồng Sản phẩm** (300 phút) — Outcomes: Hoàn thiện Figma prototype cho luồng onboarding và retention.; Đính kèm checklist đạo đức và cơ sở tâm lý.; Trình bày đặc tả thí nghiệm A/B kiểm chứng tác động.

### 3. Tầng 2 — Nhiệm vụ & Học liệu mẫu (Tasks & Resources)
- `[THEORY]` **Nghiên cứu System 1/System 2 và Mô hình Nudge đạo đức trong UX** (75 phút, ngày `2026-12-14`) — Tiêu chí: Lập bảng đối chiếu 5 tình huống UX điển hình chỉ ra tác động của System 1/System 2 và ranh giới giữa nudge hỗ trợ với thao túng.
- `[THEORY]` **Nhận diện 5 nhóm Dark Patterns và Xây dựng Checklist Đạo đức UX** (75 phút, ngày `2026-12-16`) — Tiêu chí: Hoàn thiện bộ Ethics Checklist gồm tối thiểu 10 tiêu chí kiểm tra rõ ràng, gắn với từng nhóm dark pattern. | Học liệu: https://learn.microsoft.com/en-us/azure/architecture/patterns/
- `[PRACTICE]` **Thực hành Audit 2 sản phẩm thực tế bằng Checklist Đạo đức UX** (90 phút, ngày `2026-12-18`) — Tiêu chí: Hoàn thành báo cáo audit cho 2 sản phẩm thực tế kèm ảnh chụp màn hình chú thích và đề xuất phương án thay thế đạo đức.
- `[THEORY]` **Nền tảng Prospect Theory: Loss Aversion & Anchoring trong định giá** (90 phút, ngày `2026-12-19`) — Tiêu chí: Hoàn thành ghi chú tóm tắt cơ chế Prospect Theory và liệt kê 3 ví dụ áp dụng Loss Aversion/Anchoring hợp đạo đức trong bảng giá.
- `[THEORY]` **Status-Quo Bias & Hyperbolic Discounting trong luồng UX** (90 phút, ngày `2026-12-21`) — Tiêu chí: Viết phân tích ngắn giải thích cơ chế hoạt động và 2 rủi ro đạo đức khi lạm dụng Status-Quo Bias và Hyperbolic Discounting.
- `[PRACTICE]` **Teardown 2 luồng sản phẩm thực tế theo 4 thiên kiến nhận thức** (90 phút, ngày `2026-12-23`) — Tiêu chí: Nộp báo cáo teardown 2 luồng sản phẩm chỉ rõ vị trí 4 thiên kiến, đánh giá mức độ đạo đức và đề xuất cải thiện.
- `[THEORY]` **Kiến trúc Lựa chọn, Smart Defaults & Framing trong Onboarding** (60 phút, ngày `2026-12-24`) — Tiêu chí: Tóm tắt được 3 nguyên tắc thiết kế Smart Defaults đạo đức và 3 ví dụ Framing tích cực cho luồng đăng ký/nhập cuộc. | Học liệu: https://learn.microsoft.com/en-us/azure/architecture/patterns/
- `[PRACTICE]` **Teardown & Thiết kế Luồng Nhập cuộc Không Ép buộc** (75 phút, ngày `2026-12-25`) — Tiêu chí: Hoàn thành bản teardown 1 luồng onboarding hiện có và sơ đồ luồng mới loại bỏ các bước ép buộc.

### 4. Tầng 3 — Kiểm chứng Kiến thức (Prove Mode)
- **q1 (CONCEPTUAL):** Bằng ngôn ngữ của bạn, hãy phân biệt cách hoạt động của Hệ thống 1 (System 1) và Hệ thống 2 (System 2) trong một luồng trải nghiệm người dùng, đồng thời chỉ ra ranh giới đạo đức giữa một 'cú hích' (Nudge) có ích và một mẫu thiết kế đánh lừa (Dark Pattern).
- **q2 (EXAMPLE):** Hãy nêu ví dụ cụ thể về 2 đến 3 nhóm Dark Patterns phổ biến trên ứng dụng di động, phân tích xem chúng đang khai thác điểm yếu nhận thức nào của người dùng và đề xuất cách thiết kế lại theo hướng đạo đức.
- **q3 (APPLICATION):** Giả sử bạn cần kiểm tra (audit) quy trình đăng ký dùng thử và hủy gói trả phí của một ứng dụng học tập mới. Bạn sẽ áp dụng bộ tiêu chí đạo đức UX như thế nào để đánh giá các trường hợp ngoại lệ (edge cases) và đảm bảo thiết kế không vô tình trở thành Dark Pattern?
- **Đối chứng chấm điểm:** Bài chuẩn đạt `PASSED` (96/100) vs Bài hời hợt/sai đạt `NEEDS_REVIEW` (33/100).

### 5. Tầng 4 — Phản tư Tuần (Weekly Review)
- **Tuần 1 — Điểm mạnh:** Tuần này bạn đã có một bước tiến rất tích cực với 312 phút học tập qua 4 buổi, tăng 24.8% so với mức 250 phút của tuần trước. Tỷ lệ hoàn thành kế hoạch đạt 80.0% (4 trên 5 nhiệm vụ) và đặc biệt là không có nhiệm vụ nào bị quá hạn. Mức độ thành thạo trung bình đạt 95.9% với cả 4 khái niệm đều ở mức thành thạo, cùng với 1 bài kiểm tra kiến thức đạt 96.0 điểm. Việc bạn áp dụng được kiến thức về thiên kiến mất mát và thiên kiến mặc định vào phễu rời bỏ khi người dùng mới trải nghiệm sản phẩm là một điểm sáng rất đáng khen.
- **Tuần 1 — Nút thắt:** Tuần này không ghi nhận điểm nghẽn nào nổi bật trong quá trình học của bạn. Tuy nhiên, thời lượng thực tế (312 phút) vẫn còn thấp hơn một chút so với mục tiêu đề ra (390 phút) và bạn vẫn còn 1 nhiệm vụ chưa hoàn thành. Ngoài ra, hệ thống hiện chưa có dữ liệu về tỷ lệ thực hiện các cam kết từ kỳ trước.
- **Tuần 1 — Đề xuất:** Để duy trì đà tăng trưởng này trong tuần tới, bạn hãy hướng tới mục tiêu học tối thiểu 343 phút. Bạn có thể chia nhỏ thời lượng này vào các buổi học cố định trong tuần và dành thêm một chút thời gian ôn lại khái niệm Dual-Process Theory để củng cố phần kiến thức có điểm thành thạo thấp nhất trong nhóm.
- **Tuần 2 — Điểm mạnh:** Bạn đã hoàn thành 4 phiên học (351 phút / 390 phút kế hoạch).
- **Tuần 2 — Nút thắt:** Hiện tại không có điểm nghẽn nổi bật nào trong quá trình học của bạn. Bạn chỉ còn 1 nhiệm vụ chưa hoàn thành so với kế hoạch 5 nhiệm vụ (351 phút trên tổng 390 phút dự kiến). Ngoài ra, phần ghi nhận khó khăn trong tuần đang để trống nên hệ thống chưa ghi nhận thêm trở ngại cụ thể nào.
- **Tuần 2 — Đề xuất:** Để tiếp tục duy trì đà tiến bộ trong tuần tới, bạn hãy đặt mục tiêu học tối thiểu 386 phút, sắp xếp thời gian hoàn thành nốt nhiệm vụ còn lại và tiếp tục giữ vững thói quen không để bài tập quá hạn.

### 6. Tầng 5 — Phản tư Tháng (Monthly Review)
- **Điểm mạnh:** Bạn đã hoàn thành 17 phiên học (1326 phút / 1560 phút kế hoạch).
- **Nút thắt:** Tỷ lệ tuân thủ kế hoạch đạt 85.0%.
- **Đề xuất:** Học tối thiểu 1459 phút trong kỳ tới.

### Phiếu Chấm Điểm (1–5)
| Tầng | Tiêu chí trọng tâm | Điểm (1–5) | Lỗi sư phạm nghiêm trọng (nếu có) |
|---|---|---|---|
| Tầng 1 | Cột mốc (B1.1–B1.4) | ___ | |
| Tầng 2 | Nhiệm vụ, Học liệu & Lịch (B2.1–B2.6) | ___ | |
| Tầng 3 | Kiểm chứng Kiến thức (B3.1–B3.4) | ___ | |
| Tầng 4 | Phản tư Tuần (B4.1–B4.4) | ___ | |
| Tầng 5 | Phản tư Tháng (B5.1–B5.4) | ___ | |

---
