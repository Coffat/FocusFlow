# Phiếu Đánh giá Mù Độc lập 5 Tầng — FocusFlow (Tier C Spot-Check)

> **Hướng dẫn:** Đánh giá độc lập từng gói `EVAL-01 .. EVAL-NN` theo thang hành vi **1–5** (1 = Lỗi nghiêm trọng, 3 = Đạt chuẩn cơ bản, 5 = Xuất sắc chuẩn sư phạm). Toàn bộ nhãn kịch bản, điểm tự động và siêu dữ liệu hệ thống đã được ẩn.

## Quy trình Hiệu chuẩn Người – Giám khảo AI (Calibration Guide)

- **Quadratic Weighted Kappa (QWK $\kappa_w$):** Mục tiêu $\ge 0.75$ trên thang 1–5.
- **Cohen's $\kappa$ nhị phân** tại ngưỡng đạt $\ge 3.5 / 5.0$: Mục tiêu $\ge 0.80$.
- **MAE & Signed Bias:** Mục tiêu $\text{MAE} \le 0.50$ và $|\text{Bias}| \le 0.35$.

---

## EVAL-01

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

## EVAL-02

### 1. Mục tiêu & Ràng buộc Đầu vào
- **Tiêu đề:** Convex Optimization & Applied Linear Algebra for Machine Learning
- **Mô tả:** Build rigorous mathematical mastery of linear algebra decompositions (eigenvalues, SVD, positive semidefinite matrices), convex sets and functions, Lagrangian duality, KKT optimality conditions, and convergence proofs for gradient descent, Newton's method, and proximal algorithms over 8 weeks.
- **Trình độ:** INTERMEDIATE | **Thời hạn:** 2026-12-14 → 2027-02-08 | **Phiên tối ưu:** 60 phút

### 2. Tầng 1 — Cột mốc (Milestones)
- **#1 Không gian con, Giá trị riêng & Định lý Phổ** (390 phút) — Outcomes: Chứng minh tính trực giao của vector riêng đối xứng; Phân tích hình học bốn không gian con cơ bản; Kiểm chứng phân rã phổ bằng NumPy
- **#2 Phân rã SVD & Ma trận Xác định dương (PSD)** (420 phút) — Outcomes: Chứng minh sự tồn tại và ý nghĩa hình học SVD; Kiểm tra tính xác định dương qua giá trị riêng; Xấp xỉ hạng thấp và kiểm chứng bằng NumPy
- **#3 Tập lồi, Siêu phẳng tách & Nón đối ngẫu** (390 phút) — Outcomes: Chứng minh tính lồi của đa diện, ellipsoid và nón; Phát biểu và vận dụng định lý siêu phẳng tách; Xác định nón pháp tuyến và nón đối ngẫu
- **#4 Hàm lồi, Điều kiện bậc nhất-hai & Liên hợp Fenchel** (420 phút) — Outcomes: Chứng minh tính lồi qua Hessian và bất đẳng thức Jensen; Tính hàm liên hợp Fenchel cho các hàm chuẩn; Phân tích L-smooth và tính lồi mạnh
- **#5 Hàm đối ngẫu Lagrange & Đối ngẫu mạnh (Slater)** (420 phút) — Outcomes: Thiết lập hàm Lagrange và bài toán đối ngẫu; Chứng minh đối ngẫu yếu và điều kiện Slater; Giải thích ý nghĩa hình học khoảng cách đối ngẫu
- **#6 Điều kiện KKT & Suy diễn đối ngẫu cho SVM, Lasso** (420 phút) — Outcomes: Phát biểu và chứng minh bốn điều kiện KKT; Suy diễn tay bài toán đối ngẫu của SVM; Thiết lập đối ngẫu Lasso và kiểm chứng bằng NumPy
- **#7 Hội tụ Gradient Descent & Phương pháp Newton** (420 phút) — Outcomes: Chứng minh chặn hội tụ O(1/k) cho hàm L-smooth lồi; Chứng minh hội tụ tuyến tính với tính lồi mạnh; Phân tích hội tụ bậc hai của phương pháp Newton
- **#8 Dưới vi phân (Subgradient) & Thuật toán Proximal** (420 phút) — Outcomes: Tính toán dưới vi phân và toán tử proximal; Chứng minh hội tụ của Proximal Gradient (ISTA); Cài đặt ISTA giải Lasso kiểm chứng lý thuyết

### 3. Tầng 2 — Nhiệm vụ & Học liệu mẫu (Tasks & Resources)
- `[THEORY]` **Lý thuyết: Bốn không gian con cơ bản & Phép chiếu trực giao** (90 phút, ngày `2026-12-14`) — Tiêu chí: Vẽ được sơ đồ bốn không gian con và chứng minh bằng tay tính trực giao giữa không gian hàng và không gian rỗng.
- `[THEORY]` **Lý thuyết: Giá trị riêng, Tính trực giao & Định lý Phổ** (90 phút, ngày `2026-12-15`) — Tiêu chí: Hoàn thành chứng minh bằng tay tính trực giao của vector riêng đối xứng và dạng phân rã QΛQ^T.
- `[PRACTICE]` **Thực hành: Phân rã phổ bằng tay và kiểm chứng với NumPy** (90 phút, ngày `2026-12-17`) — Tiêu chí: Tính đúng bằng tay phân rã phổ cho 2 ma trận đối xứng 3x3 và chạy script NumPy xác nhận sai số tái tạo < 1e-12. | Học liệu: https://numpy.org/doc/stable/
- `[REVIEW]` **Ôn tập: Củng cố Không gian con & Định lý Phổ** (60 phút, ngày `2026-12-19`) — Tiêu chí: Tự trình bày lại trọn vẹn chứng minh Định lý Phổ và giải thích ý nghĩa hình học của bốn không gian con trong 60 phút.
- `[PROJECT]` **Dự án nhỏ: Phân tích phổ ma trận hiệp phương sai bằng NumPy** (60 phút, ngày `2026-12-19`) — Tiêu chí: Hoàn thành script NumPy phân rã phổ ma trận hiệp phương sai, kiểm chứng Q^T Q = I và viết tóm tắt ý nghĩa hình học. | Học liệu: https://numpy.org/doc/stable/
- `[THEORY]` **Lý thuyết & Chứng minh sự tồn tại của Phân rã SVD** (90 phút, ngày `2026-12-19`) — Tiêu chí: Hoàn thành bản chứng minh viết tay định lý tồn tại SVD và vẽ sơ đồ minh họa tác động hình học lên hình cầu đơn vị.
- `[THEORY]` **Lý thuyết Ma trận Xác định dương (PSD/PD) & Tiêu chuẩn Giá trị riêng** (90 phút, ngày `2026-12-22`) — Tiêu chí: Chứng minh hoàn chỉnh mối liên hệ giữa x^T A x >= 0 với mọi x và điều kiện tất cả giá trị riêng >= 0.
- `[PRACTICE]` **Thực hành giải tay SVD, Giả nghịch đảo & Kiểm tra PSD** (90 phút, ngày `2026-12-23`) — Tiêu chí: Giải đúng ít nhất 2 bài tập phân rã SVD bằng tay và chứng minh hoàn chỉnh tính PSD của A^T A.

### 4. Tầng 3 — Kiểm chứng Kiến thức (Prove Mode)
- **q1 (CONCEPTUAL):** Bằng lời của bạn, hãy giải thích tại sao các vector riêng ứng với các giá trị riêng khác nhau của một ma trận đối xứng thực luôn trực giao với nhau, và điều này liên hệ thế nào đến phép phân rã phổ?
- **q2 (EXAMPLE):** Khi thực hành phân rã phổ một ma trận đối xứng bằng tay rồi kiểm chứng bằng NumPy, người học thường mắc lỗi gì khiến kết quả Q * Lambda * Q^T không khớp lại ma trận ban đầu, và cần kiểm tra những điều kiện biên nào?
- **q3 (APPLICATION):** Giả sử bạn cần phân tích phổ cho một ma trận hiệp phương sai bằng NumPy và giải thích ý nghĩa hình học của bốn không gian con cơ bản liên quan đến phép biến đổi này. Bạn sẽ thiết kế các bước tính toán và kiểm chứng như thế nào?
- **Đối chứng chấm điểm:** Bài chuẩn đạt `PASSED` (100/100) vs Bài hời hợt/sai đạt `NEEDS_REVIEW` (24/100).

### 5. Tầng 4 — Phản tư Tuần (Weekly Review)
- **Tuần 1 — Điểm mạnh:** Dù tuần qua chưa có phiên học tập trung nào được ghi nhận trên hệ thống, bạn vẫn giữ được sự chủ động khi đọc các chương sách giáo khoa ngoại tuyến và dành thời gian phản tư lại quá trình học của mình. Bạn cũng đã thử sức với 1 bài kiểm tra kiến thức. Hiện tại chưa có tín hiệu tích cực nổi bật nào được ghi nhận từ số liệu thực hành, nhưng việc duy trì tiếp cận tài liệu là một điểm tựa tốt để bạn bắt đầu.
- **Tuần 1 — Nút thắt:** Điểm nghẽn chính trong tuần này là bạn chưa có phiên học thực hành nào (0 phiên học và 0 phút hoàn thành so với kế hoạch 480 phút, 0 trên 6 nhiệm vụ được hoàn thành, tỷ lệ tuân thủ đạt 0.0%). Xu hướng học tập hiện tại đang ổn định so với kỳ trước. Mức độ thành thạo trung bình đạt 23.0%, trong đó khái niệm "Không gian con" đang có mức thành thạo thấp nhất. Bài kiểm tra kiến thức duy nhất với điểm trung bình 24.0 hiện vẫn cần được xem lại. Ngoài ra, dữ liệu về tỷ lệ thực hiện hành động từ kỳ trước hiện chưa có.
- **Tuần 1 — Đề xuất:** Trong tuần tới, bạn hãy hướng tới mục tiêu hoàn thành ít nhất 3 phiên học thực hành để từng bước xây dựng lại nhịp độ. Bạn có thể bắt đầu bằng việc đưa những nội dung đã đọc từ sách giáo khoa vào các phiên học ngắn, ưu tiên ôn tập lại khái niệm "Không gian con" và xem lại bài kiểm tra kiến thức còn tồn đọng.
- **Tuần 2 — Điểm mạnh:** Bạn đã hoàn thành 0 phiên học (0 phút / 480 phút kế hoạch).
- **Tuần 2 — Nút thắt:** Tỷ lệ tuân thủ kế hoạch đạt 0.0%.
- **Tuần 2 — Đề xuất:** Hoàn thành ít nhất 3 phiên học trong kỳ tới.

### 6. Tầng 5 — Phản tư Tháng (Monthly Review)
- **Điểm mạnh:** Trong 31 ngày qua, dù chưa có phiên học nào được ghi nhận, bạn vẫn giữ lộ trình học tập mở và thực hiện được 2 lần nhìn lại hàng tuần cùng 1 bài kiểm tra kiến thức. Xu hướng học tập nhìn chung ổn định so với kỳ trước. Hiện tại hệ thống chưa ghi nhận tín hiệu tích cực nào và cũng đang thiếu dữ liệu về tỷ lệ thực hiện hành động tiếp nối.
- **Nút thắt:** Điểm nghẽn chính của tháng này là bạn chưa có phiên học thực hành nào (0 phiên học và 0 phút hoàn thành so với kế hoạch 1920 phút, 0 trên 23 nhiệm vụ được hoàn thành). Tỷ lệ giữ cam kết hàng tuần đang ở mức 0.0%. Mức thành thạo trung bình hiện đạt 23.0% trên 4 khái niệm (đều ở mức Mới bắt đầu, trong đó thấp nhất là Không gian con), và bài kiểm tra kiến thức duy nhất với điểm trung bình 24.0 vẫn cần được ôn tập lại.
- **Đề xuất:** Để tạo đà cho tháng tới, bạn nên điều chỉnh chiến lược theo hướng bắt đầu thật nhẹ nhàng với các phiên học ngắn để phá vỡ sức ỳ, thay vì đặt mục tiêu quá lớn ngay từ đầu. Hãy ưu tiên hoàn thành ít nhất 3 phiên học trong kỳ tới và dành thời gian ôn lại khái niệm Không gian con.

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

## EVAL-04

### 1. Mục tiêu & Ràng buộc Đầu vào
- **Tiêu đề:** Production Async Rust with Tokio, Pinning, Tower & Backpressure
- **Mô tả:** Master Rust's Future polling model, Pin/Unpin self-referential state machines, Tokio work-stealing runtime internals, cancellation safety in select!, Tower service middleware, and structured graceful shutdown for a high-throughput TCP proxy in 8 weeks.
- **Trình độ:** ADVANCED | **Thời hạn:** 2026-12-14 → 2027-02-08 | **Phiên tối ưu:** 60 phút

### 2. Tầng 1 — Cột mốc (Milestones)
- **#1 Future Polling, Waker & Pin<&mut Self>** (390 phút) — Outcomes: Viết Future thủ công với Context và Waker vtable; Xử lý Pin<&mut Self> cho struct tự tham chiếu; Phân biệt Unpin và structural pinning an toàn
- **#2 HRTB, Async Traits & Custom Combinators** (360 phút) — Outcomes: Áp dụng Higher-Ranked Trait Bounds cho async closure; Xây dựng Stream combinator tùy chỉnh với pin-project; Kiểm tra Undefined Behavior trong unsafe Pin bằng Miri
- **#3 Tokio Work-Stealing Scheduler & I/O Driver** (360 phút) — Outcomes: Giải thích cơ chế work-stealing và cooperative task yielding; Phát hiện blocking thread làm treo Tokio worker; Chẩn đoán task contention và poll latency qua tokio-console
- **#4 Cancellation Safety trong select! & Loom Testing** (360 phút) — Outcomes: Nhận diện Future mất dữ liệu khi drop giữa chừng; Thiết kế lại luồng select! đảm bảo cancellation safety; Mô hình hóa và kiểm tra deadlock bằng Loom
- **#5 Tower Service Trait, Layer & Backpressure** (360 phút) — Outcomes: Cài đặt Tower Service và poll_ready chuẩn backpressure; Kết hợp các Layer giới hạn đồng thời và timeout; Tránh rò rỉ permit khi Future bị hủy sớm
- **#6 Structured Concurrency & Graceful Shutdown** (300 phút) — Outcomes: Dùng CancellationToken và TaskTracker quản lý vòng đời task; Thực hiện connection draining cho request đang xử lý; Đảm bảo không còn task mồ côi sau shutdown
- **#7 Xây dựng Tokio + Tower TCP/HTTP Reverse Proxy** (420 phút) — Outcomes: Chuyển tiếp luồng TCP/HTTP với bộ đệm giới hạn kích thước; Áp dụng Tower backpressure và rate limiting cho upstream; Tích hợp cơ chế shutdown sạch cho toàn bộ proxy
- **#8 Benchmark 50k Kết nối & Tối ưu Bộ nhớ** (360 phút) — Outcomes: Thiết lập benchmark mô phỏng 50k kết nối TCP đồng thời; Tối ưu độ trễ p99 và cấp phát bộ nhớ; Xác minh bộ nhớ ổn định khi upstream quá tải

### 3. Tầng 2 — Nhiệm vụ & Học liệu mẫu (Tasks & Resources)
- `[THEORY]` **Cơ chế Future Polling, Context và Waker Vtable** (60 phút, ngày `2026-12-14`) — Tiêu chí: Tóm tắt được sơ đồ chuyển trạng thái của Future và vai trò từng hàm trong RawWakerVTable (clone, wake, wake_by_ref, drop). | Học liệu: https://doc.rust-lang.org/std/, https://tokio.rs/tokio/tutorial
- `[PRACTICE]` **Cài đặt Custom Future và Waker thủ công (Compiler-Driven Lab)** (90 phút, ngày `2026-12-14`) — Tiêu chí: Biên dịch và chạy thành công bài lab custom Future không bị busy-loop hoặc mất tín hiệu wake. | Học liệu: https://doc.rust-lang.org/std/
- `[PRACTICE]` **Xây dựng Self-Referential Struct và xử lý Pin<&mut Self>** (90 phút, ngày `2026-12-16`) — Tiêu chí: Code lab biên dịch sạch, chứng minh được lỗi biên dịch khi cố move !Unpin struct và truy cập trường hợp lệ qua Pin. | Học liệu: https://doc.rust-lang.org/std/, https://doc.rust-lang.org/book/
- `[REVIEW]` **Ôn tập Unpin, Structural Pinning và rà soát lỗi Unsafe Pin** (60 phút, ngày `2026-12-18`) — Tiêu chí: Hoàn thành checklist rà soát an toàn Pin (Drop guarantee, Unpin implementation) cho 3 mẫu struct tự tham chiếu. | Học liệu: https://doc.rust-lang.org/std/
- `[PROJECT]` **Dự án nhỏ: Custom Future State Machine hoàn chỉnh** (90 phút, ngày `2026-12-19`) — Tiêu chí: Biên dịch và chạy thành công custom Future với unit tests xác minh không rò rỉ bộ nhớ và wake đúng thời điểm. | Học liệu: https://doc.rust-lang.org/std/, https://tokio.rs/tokio/tutorial
- `[THEORY]` **Phân tích HRTB for<'a> và Async Trait Lifetime Bounds** (60 phút, ngày `2026-12-19`) — Tiêu chí: Tóm tắt được 3 mẫu lỗi E0308/lifetime với async closure và cách viết bound HRTB tương ứng biên dịch thành công. | Học liệu: https://doc.rust-lang.org/std/, https://doc.rust-lang.org/book/
- `[PRACTICE]` **Lab biên dịch HRTB & Xây dựng Stream Combinator với pin-project** (120 phút, ngày `2026-12-21`) — Tiêu chí: Stream combinator tùy chỉnh biên dịch không cảnh báo và vượt qua các test case xử lý chuỗi dữ liệu bất đồng bộ với future !Unpin. | Học liệu: https://doc.rust-lang.org/std/
- `[REVIEW]` **Kiểm toán Unsafe Pin & Phát hiện UB bằng Miri** (90 phút, ngày `2026-12-23`) — Tiêu chí: Tái hiện được ít nhất 1 báo cáo UB trên Miri từ code unsafe Pin sai chuẩn và sửa triệt để để cargo miri test báo 0 lỗi. | Học liệu: https://doc.rust-lang.org/std/

### 4. Tầng 3 — Kiểm chứng Kiến thức (Prove Mode)
- **q1 (CONCEPTUAL):** Giải thích bằng lời của bạn tại sao một Future tự tham chiếu (self-referential struct) lại cần Pin<&mut Self> trong hàm poll, và điều gì sẽ xảy ra với bộ nhớ nếu ta di chuyển (move) struct đó sau khi nó đã bắt đầu chạy?
- **q2 (EXAMPLE):** Khi tự cài đặt Future và Waker thủ công, một lỗi phổ biến là trả về Poll::Pending nhưng quên không lưu hoặc không gọi Waker từ Context. Hãy nêu cụ thể hậu quả của lỗi này đối với executor và cách khắc phục đúng.
- **q3 (APPLICATION):** Giả sử bạn đang viết một struct Future chứa một Future con bên trong và cần dùng structural pinning để gọi poll trên Future con đó. Bạn phải đảm bảo những điều kiện an toàn nào khi dùng unsafe để thực hiện pin projection, và tại sao không thể bỏ qua các kiểm tra này?
- **Đối chứng chấm điểm:** Bài chuẩn đạt `PASSED` (100/100) vs Bài hời hợt/sai đạt `NEEDS_REVIEW` (44/100).

### 5. Tầng 4 — Phản tư Tuần (Weekly Review)
- **Tuần 1 — Điểm mạnh:** Tuần vừa qua bạn đã có một bước tiến rất đáng khích lệ với tổng thời gian học đạt 357 phút (tăng 38.9% so với mức 257 phút của tuần trước). Bạn đã hoàn thành 4/5 nhiệm vụ theo kế hoạch, đạt tỷ lệ tuân thủ 80.0% và không để tồn đọng nhiệm vụ quá hạn nào. Đặc biệt, bạn phân bổ thời gian khá cân bằng giữa Thực hành (178 phút), Ôn tập (90 phút) và Lý thuyết (89 phút). Mức độ thành thạo trung bình đạt 100.0% trên cả 5 nội dung, cùng với 1 bài kiểm tra kiến thức đạt 100.0 điểm. Việc bạn tự giải quyết được khúc mắc về Pin projection và tự viết được một Future timer tùy chỉnh là điểm sáng rất tuyệt vời.
- **Tuần 1 — Nút thắt:** Hiện tại không có điểm nghẽn nổi bật nào trong quá trình học của bạn, chỉ có 1 nhiệm vụ chưa hoàn thành so với kế hoạch 420 phút ban đầu. Ngoài ra, hệ thống chưa có dữ liệu về tỷ lệ thực hiện cam kết từ kỳ trước (do chưa có cam kết kỳ trước) và phần chia sẻ khó khăn trong phản tư của bạn đang để trống, nên chưa thể đánh giá thêm các trở ngại tiềm ẩn nếu có.
- **Tuần 1 — Đề xuất:** Để tiếp tục duy trì đà tăng trưởng tích cực này, bạn hãy đặt mục tiêu học tối thiểu 393 phút trong tuần tới, đồng thời giữ vững tỷ lệ hoàn thành nhiệm vụ và ghi chú lại những khó khăn nếu gặp phải để dễ dàng điều chỉnh kịp thời.
- **Tuần 2 — Điểm mạnh:** Bạn đã hoàn thành 5 phiên học (420 phút / 420 phút kế hoạch).
- **Tuần 2 — Nút thắt:** Tuần vừa qua không ghi nhận điểm nghẽn nổi bật nào: bạn không có nhiệm vụ quá hạn và cũng không gặp vướng mắc nào trong phần phản tư cuối tuần. Dù vậy, để duy trì phong độ ổn định, bạn vẫn nên tiếp tục theo dõi sát sao tiến độ và ghi chú lại ngay nếu có bất kỳ khó khăn nào phát sinh ở những tuần tới.
- **Tuần 2 — Đề xuất:** Trong tuần tiếp theo, bạn hãy tập trung giữ vững nhịp độ học tập ổn định tối thiểu 420 phút như kế hoạch đã đề xuất, đồng thời tiếp tục duy trì sự cân bằng giữa các loại hình học tập và ghi lại phản tư cuối tuần.

### 6. Tầng 5 — Phản tư Tháng (Monthly Review)
- **Điểm mạnh:** Chúc mừng bạn đã có một tháng học tập rất ấn tượng! Thời lượng học của bạn đạt 1554 phút, tăng 38.9% so với mức 1119 phút của kỳ trước. Bạn đã hoàn thành 18 trên 20 nhiệm vụ với tỷ lệ tuân thủ 90.0% và không để nhiệm vụ nào bị quá hạn. Tỷ lệ giữ cam kết hàng tuần đạt 100.0% qua 2 lần nhìn lại. Đặc biệt, bạn đã vượt qua 1 bài kiểm tra kiến thức với điểm số 100.0 và duy trì mức độ thành thạo trung bình 100.0% trên cả 5 khái niệm, cho thấy sự nắm vững rất tốt các kiến thức thực hành.
- **Nút thắt:** Tháng này bạn không gặp điểm nghẽn nào nổi bật. Tuy nhiên, hệ thống hiện chưa có dữ liệu về tỷ lệ thực hiện các hành động cam kết từ kỳ trước, và số lượng khái niệm đạt mức thành thạo cũng chưa có sự tăng thêm (giữ nguyên 5 khái niệm). Bên cạnh đó, tổng thời lượng học 1554 phút vẫn còn thiếu một chút so với kế hoạch 1680 phút ban đầu.
- **Đề xuất:** Cho tháng tới, chiến lược trọng tâm là duy trì nhịp độ học tập đều đặn để chạm mốc tối thiểu 1680 phút theo kế hoạch. Đồng thời, bạn hãy thử thách bản thân với các chủ đề hoặc cột mốc kiến thức mới để mở rộng số lượng khái niệm thành thạo, và nhớ theo dõi, đánh dấu hoàn thành các hành động cam kết hàng tuần để có dữ liệu đánh giá đầy đủ hơn.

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
- **Tiêu đề:** Xây dựng hệ thống RAG & MLOps Production có Hybrid Search và Eval Gate
- **Mô tả:** Thiết kế và vận hành hệ thống RAG chịu tải thực tế trong 6 tuần: chunking có cấu trúc, Hybrid Search (BM25 + pgvector HNSW + RRF), Cross-Encoder Reranking, offline Golden Eval (Recall@k, Faithfulness), chống Prompt Injection trong ngữ cảnh RAG và theo dõi chi phí/độ trễ.
- **Trình độ:** INTERMEDIATE | **Thời hạn:** 2026-12-14 → 2027-01-25 | **Phiên tối ưu:** 60 phút

### 2. Tầng 1 — Cột mốc (Milestones)
- **#1 Kiến trúc Dịch vụ RAG FastAPI & Ingestion Có Cấu Trúc** (450 phút) — Outcomes: Thiết kế endpoint RAG bằng FastAPI và Pydantic v2; Cài đặt chunking 300-500 tokens có 15% overlap; Kiểm tra URL ingestion bằng SSRF allowlist an toàn
- **#2 Lưu trữ Vector pgvector HNSW & Baseline Retrieval** (510 phút) — Outcomes: Cấu hình bảng PostgreSQL pgvector và chỉ mục HNSW; Đo baseline Recall@5, MRR và p95 latency ban đầu; Phân tích lỗi retrieval gây hallucination từ prototype cũ
- **#3 Hybrid Search BM25 + pgvector & Reciprocal Rank Fusion** (480 phút) — Outcomes: Triển khai BM25 lexical search song song với vector search; Hợp nhất top-k bằng thuật toán RRF với k=60; So sánh Recall@25 giữa Dense Search và Hybrid Search
- **#4 Cross-Encoder Reranking & Tối ưu Độ trễ p95** (510 phút) — Outcomes: Tích hợp Cross-Encoder rerank top-25 xuống top-5 ngữ cảnh; Áp dụng prompt caching giảm độ trễ gọi LLM; Đánh giá trade-off giữa chất lượng rerank và p95 latency
- **#5 Offline Golden Eval & CI Regression Gate** (480 phút) — Outcomes: Tạo tập Golden Eval có câu hỏi và ground-truth; Tính tự động Recall@5 và Citation Faithfulness bằng script; Cấu hình CI gate chặn merge nếu tụt ngưỡng
- **#6 Phòng thủ Prompt Injection & Observability Chi phí/Độ trễ** (390 phút) — Outcomes: Cô lập đoạn trích trong thẻ untrusted_knowledge_context rõ ràng; Kiểm thử bộ payload Prompt Injection phổ biến trên RAG; Theo dõi token, chi phí và p95 latency theo request

### 3. Tầng 2 — Nhiệm vụ & Học liệu mẫu (Tasks & Resources)
- `[THEORY]` **Thiết kế kiến trúc FastAPI RAG, Pydantic v2 & chuẩn Chunking ngữ nghĩa** (60 phút, ngày `2026-12-14`) — Tiêu chí: Hoàn thành sơ đồ luồng dữ liệu Ingestion API và bảng thông số chunking (300-500 tokens, 15% overlap) kèm danh sách quy tắc SSRF allowlist. | Học liệu: #knowledge-source-01a25577-9117-79fc-ba76-6ddd5c8e37f3, https://fastapi.tiangolo.com/tutorial/
- `[PRACTICE]` **Xây dựng Endpoint RAG Ingestion bằng FastAPI & Pydantic v2** (90 phút, ngày `2026-12-14`) — Tiêu chí: Endpoint `/ingest` chạy thành công trên local, validate đúng schema đầu vào/đầu ra và trả về mã lỗi HTTP rõ ràng khi payload sai. | Học liệu: https://fastapi.tiangolo.com/tutorial/
- `[PRACTICE]` **Cài đặt Semantic Chunking 300-500 tokens có 15% overlap** (90 phút, ngày `2026-12-15`) — Tiêu chí: Script chunking xử lý được tài liệu mẫu, 100% chunk nằm trong khoảng 300-500 tokens (trừ chunk cuối) với tỷ lệ overlap đạt 15%. | Học liệu: #knowledge-source-01a25577-9117-79fc-ba76-6ddd5c8e37f3
- `[REVIEW]` **Kiểm thử SSRF Allowlist & rà soát chất lượng Ingestion** (90 phút, ngày `2026-12-17`) — Tiêu chí: Vượt qua bộ unit test SSRF (chặn localhost, 169.254.169.254, dải IP private) và xác nhận không có chunk rỗng. | Học liệu: #knowledge-source-01a25577-9117-79fc-ba76-6ddd5c8e37f3, https://fastapi.tiangolo.com/tutorial/
- `[PROJECT]` **Tích hợp & chạy benchmark Pipeline Ingest 50 tài liệu** (120 phút, ngày `2026-12-18`) — Tiêu chí: Pipeline ingest thành công 50 tài liệu không lỗi, vượt qua toàn bộ unit test SSRF và xuất báo cáo thống kê số chunk/tài liệu. | Học liệu: #knowledge-source-01a25577-9117-79fc-ba76-6ddd5c8e37f3, https://fastapi.tiangolo.com/tutorial/
- `[THEORY]` **Nắm vững pgvector, Cosine Similarity và tham số chỉ mục HNSW** (60 phút, ngày `2026-12-19`) — Tiêu chí: Liệt kê được bộ tham số HNSW khởi tạo phù hợp và giải thích được tác động của ef_search lên tốc độ truy vấn. | Học liệu: #knowledge-source-01a25577-9117-79fc-ba76-6ddd5c8e37f3, https://www.postgresqltutorial.com/
- `[PRACTICE]` **Cấu hình bảng PostgreSQL pgvector, Alembic migration và chỉ mục HNSW** (90 phút, ngày `2026-12-21`) — Tiêu chí: Migration chạy thành công, dữ liệu embedding được nạp vào bảng và câu lệnh EXPLAIN ANALYZE xác nhận truy vấn sử dụng HNSW index. | Học liệu: https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html, https://www.postgresqltutorial.com/
- `[PRACTICE]` **Xây dựng script đo Baseline Recall@5, MRR và p95 latency** (90 phút, ngày `2026-12-22`) — Tiêu chí: Script chạy không lỗi trên tập câu hỏi mẫu và xuất ra được 3 chỉ số: Recall@5, MRR, p95 latency (ms). | Học liệu: #knowledge-source-01a25577-9117-79fc-ba76-6ddd5c8e37f3

### 4. Tầng 3 — Kiểm chứng Kiến thức (Prove Mode)
- **q1 (CONCEPTUAL):** Giải thích ý chính của Kiến trúc Dịch vụ RAG FastAPI & Ingestion Có Cấu Trúc bằng lời của bạn.
- **q2 (EXAMPLE):** Nêu một lỗi thường gặp với nội dung này và cách bạn phát hiện, khắc phục nó.
- **q3 (APPLICATION):** Áp dụng kiến thức này để giải quyết một tình huống mới mà bạn tự đặt ra.
- **Đối chứng chấm điểm:** Bài chuẩn đạt `PASSED` (96/100) vs Bài hời hợt/sai đạt `NEEDS_REVIEW` (26/100).

### 5. Tầng 4 — Phản tư Tuần (Weekly Review)
- **Tuần 1 — Điểm mạnh:** Bạn đã hoàn thành 4 phiên học (270 phút / 540 phút kế hoạch).
- **Tuần 1 — Nút thắt:** Hiện còn 3 nhiệm vụ quá hạn cần rà soát và sắp xếp lại.
- **Tuần 1 — Đề xuất:** Để nhanh chóng lấy lại nhịp độ học tập trong tuần tới, bạn hãy ưu tiên giải quyết dứt điểm 3 nhiệm vụ đang quá hạn trước khi nhận thêm bài mới, đồng thời đặt mục tiêu học tối thiểu 300 phút. Bạn có thể chia nhỏ thời gian học đều đặn các ngày trong tuần để tránh bị dồn việc vào cuối tuần nếu công việc đột xuất phát sinh.
- **Tuần 2 — Điểm mạnh:** Tuần này bạn đã có bước tiến tích cực khi tổng thời lượng học đạt 297 phút, tăng 10.0% so với mức 270 phút của tuần trước. Bạn đã hoàn thành 4 nhiệm vụ trong 4 phiên học, với mức độ thành thạo trung bình đạt 96.0% trên 4 khái niệm và vượt qua 1 bài kiểm tra kiến thức với điểm trung bình 96.0. Việc bạn chủ động nhận diện cần dọn dứt điểm các bài tồn đọng trước khi chuyển sang phần mới cũng là một điểm sáng rất đáng ghi nhận.
- **Tuần 2 — Nút thắt:** Điểm nghẽn chính hiện tại là bạn vẫn còn 2 nhiệm vụ quá hạn chưa xử lý (trong đó có 1 nhiệm vụ tồn đọng từ trước) và tỷ lệ bám sát kế hoạch đạt 57.1% (hoàn thành 4 trên 7 nhiệm vụ dự kiến). Về cam kết kỳ trước, bạn chưa đạt mục tiêu xử lý hết 3 nhiệm vụ quá hạn (hiện còn 2 nhiệm vụ) và chỉ thiếu một chút nữa là chạm mốc 300 phút (đạt 297 phút). Ngoài ra, phần chia sẻ khó khăn tuần này đang bị trống nên hệ thống chưa có thêm dữ liệu về trở ngại cụ thể của bạn.
- **Tuần 2 — Đề xuất:** Trong tuần tới, bạn hãy ưu tiên giải quyết dứt điểm 2 nhiệm vụ đang quá hạn để mở đường cho phần kiến thức tiếp theo, đồng thời nâng tổng thời lượng học lên tối thiểu 327 phút để duy trì đà tăng trưởng hiện tại.

### 6. Tầng 5 — Phản tư Tháng (Monthly Review)
- **Điểm mạnh:** Bạn đã hoàn thành 14 phiên học (1134 phút / 2160 phút kế hoạch).
- **Nút thắt:** Hiện còn 2 nhiệm vụ quá hạn cần rà soát và sắp xếp lại.
- **Đề xuất:** Xử lý hết 2 nhiệm vụ đang quá hạn. Học tối thiểu 1247 phút trong kỳ tới.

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

## EVAL-07

### 1. Mục tiêu & Ràng buộc Đầu vào
- **Tiêu đề:** Go Distributed Systems: Concurrency, gRPC, Raft Consensus & Fault Tolerance
- **Mô tả:** Xây dựng nền tảng hệ thống phân tán bằng Go trong 10 tuần: làm chủ Goroutines, Channels, Context cancellation, gRPC streaming, Raft leader election & log replication, idempotent RPC retries và OpenTelemetry distributed tracing.
- **Trình độ:** INTERMEDIATE | **Thời hạn:** 2026-12-14 → 2027-02-22 | **Phiên tối ưu:** 60 phút

### 2. Tầng 1 — Cột mốc (Milestones)
- **#1 Go Memory Model, Mutex & Race Detector** (480 phút) — Outcomes: Áp dụng happens-before với sync.Mutex và RWMutex an toàn.; Sửa triệt để lỗi shared map race condition.; Thiết lập quy trình kiểm thử go test -race.
- **#2 Channels, Context Cancellation & Errgroup** (480 phút) — Outcomes: Phân biệt buffered và unbuffered channel tránh deadlock.; Lan truyền context.WithTimeout hủy tác vụ đúng hạn.; Điều phối worker pool bằng errgroup không rò rỉ.
- **#3 Protobuf Contracts & gRPC Bidirectional Streaming** (510 phút) — Outcomes: Định nghĩa schema Protobuf v3 và sinh mã Go.; Cài đặt gRPC bidirectional streaming kiểm soát backpressure.
- **#4 Idempotent RPC Retries & Error Handling** (450 phút) — Outcomes: Thiết kế bảng lưu idempotency key chống thực thi trùng.; Cài đặt retry exponential backoff kèm jitter cho gRPC.
- **#5 OpenTelemetry Tracing & Đo lường p99 Latency** (420 phút) — Outcomes: Lan truyền trace context xuyên suốt các cuộc gọi gRPC.; Thu thập span và thống kê độ trễ p99 chính xác.
- **#6 Raft State Machine & Leader Election** (570 phút) — Outcomes: Xây dựng vòng đời Follower, Candidate, Leader theo term.; Cài đặt RequestVote RPC và randomized election timeout.
- **#7 Raft Log Replication & Safety Guarantees** (630 phút) — Outcomes: Đồng bộ log entry giữa leader và follower qua AppendEntries.; Xử lý xung đột log và cập nhật commitIndex theo quorum.
- **#8 Write-Ahead Log (WAL) & Log Snapshotting** (510 phút) — Outcomes: Ghi term, votedFor và log vào WAL trước khi phản hồi.; Nén log cũ bằng snapshot để phục hồi nhanh sau crash.
- **#9 Xây dựng Key-Value Store 3-Node tích hợp Raft** (570 phút) — Outcomes: Ánh xạ lệnh Put/Get/Delete vào Raft state machine.; Đảm bảo linearizable read và chuyển tiếp request tới leader.
- **#10 Network Partition Chaos Test & Tối ưu Production** (540 phút) — Outcomes: Viết fault-injection test mô phỏng mất gói và chia cắt mạng.; Xác minh cụm tự phục hồi không xảy ra split-brain.; Chạy toàn bộ bộ test sạch 100% với go test -race.

### 3. Tầng 2 — Nhiệm vụ & Học liệu mẫu (Tasks & Resources)
- `[THEORY]` **Nắm vững Go Memory Model và quan hệ Happens-Before** (60 phút, ngày `2026-12-14`) — Tiêu chí: Tóm tắt được 3 quy tắc happens-before cốt lõi và phân biệt được khi nào dùng Mutex vs RWMutex. | Học liệu: https://go.dev/doc/effective_go, #knowledge-source-01a25574-4b28-7925-8ac3-412d57df959a
- `[PRACTICE]` **Thực hành bảo vệ tài nguyên dùng chung với sync.Mutex và RWMutex** (90 phút, ngày `2026-12-15`) — Tiêu chí: Hoàn thành benchmark so sánh hiệu năng đọc/ghi giữa Mutex và RWMutex với 100 goroutines. | Học liệu: https://go.dev/tour/welcome/1, https://go.dev/doc/effective_go
- `[PRACTICE]` **Gỡ lỗi và sửa triệt để Shared Map Race Condition** (90 phút, ngày `2026-12-16`) — Tiêu chí: Sửa xong toàn bộ test case gây crash shared map và xác minh không còn panic khi chạy stress test. | Học liệu: https://go.dev/doc/effective_go, #knowledge-source-01a25574-4b28-7925-8ac3-412d57df959a
- `[PRACTICE]` **Thiết lập quy trình kiểm thử tự động với go test -race** (90 phút, ngày `2026-12-17`) — Tiêu chí: Chạy lệnh go test -race ./... phát hiện được lỗi cố ý cài vào và pass 100% sau khi sửa. | Học liệu: #knowledge-source-01a25574-4b28-7925-8ac3-412d57df959a, https://go.dev/doc/effective_go
- `[REVIEW]` **Ôn tập Go Memory Model, Locking Patterns và Race Detector** (60 phút, ngày `2026-12-18`) — Tiêu chí: Hoàn thành checklist tự kiểm tra an toàn đồng thời (concurrency safety checklist) cho code Go. | Học liệu: https://go.dev/doc/effective_go
- `[PROJECT]` **Lab tổng hợp: Xây dựng Concurrent Map an toàn với go test -race** (90 phút, ngày `2026-12-19`) — Tiêu chí: Vượt qua bài lab concurrent map với go test -race -count=10 ./... sạch 100%, không có warning hay race. | Học liệu: #knowledge-source-01a25574-4b28-7925-8ac3-412d57df959a, https://go.dev/doc/effective_go
- `[THEORY]` **Nền tảng Buffered vs Unbuffered Channels & Phòng tránh Deadlock** (60 phút, ngày `2026-12-19`) — Tiêu chí: Tóm tắt được 3 tình huống gây channel deadlock (gửi/nhận không có goroutine đối ứng, đóng channel sai phía, select thiếu nhánh thoát) và cách phòng tránh. | Học liệu: #knowledge-source-01a25574-4b28-7925-8ac3-412d57df959a
- `[PRACTICE]` **Thực hành Lab: Tái hiện và Sửa lỗi Channel Deadlock với go test -race** (90 phút, ngày `2026-12-21`) — Tiêu chí: Hoàn thành bộ unit test gồm ít nhất 3 case truyền nhận channel song song chạy pass 100% với lệnh go test -race -count=10. | Học liệu: #knowledge-source-01a25574-4b28-7925-8ac3-412d57df959a

### 4. Tầng 3 — Kiểm chứng Kiến thức (Prove Mode)
- **q1 (CONCEPTUAL):** Bạn hãy giải thích bằng lời của mình quan hệ 'happens-before' trong Go Memory Model có ý nghĩa gì, và vì sao việc gọi Unlock() trên một sync.Mutex ở goroutine này lại đảm bảo dữ liệu được nhìn thấy an toàn ở goroutine khác khi gọi Lock()?
- **q2 (EXAMPLE):** Hãy nêu một ví dụ cụ thể về lỗi race condition khi nhiều goroutine cùng truy cập một map dùng chung trong Go, hậu quả thường gặp là gì và bạn sẽ sửa lỗi đó như thế nào bằng sync.Mutex hoặc sync.RWMutex?
- **q3 (APPLICATION):** Khi thiết lập quy trình kiểm thử với `go test -race` cho một thư viện concurrent map, tại sao bạn vẫn cần viết các test case mô phỏng nhiều goroutine chạy đồng thời và kiểm tra các trường hợp biên thay vì chỉ chạy `go test -race` trên một test tuần tự đơn giản?
- **Đối chứng chấm điểm:** Bài chuẩn đạt `PASSED` (96/100) vs Bài hời hợt/sai đạt `NEEDS_REVIEW` (48/100).

### 5. Tầng 4 — Phản tư Tuần (Weekly Review)
- **Tuần 1 — Điểm mạnh:** Chúc mừng bạn đã có một tuần học tập rất tích cực! Tổng thời lượng học của bạn đạt 468 phút, tăng 42.7% so với mức 328 phút của tuần trước, và bạn đã hoàn thành 5 trên 7 nhiệm vụ với tỷ lệ tuân thủ kế hoạch 71.4%. Đặc biệt, mức độ thành thạo trung bình đạt 96.2% cùng với việc vượt qua 1 bài kiểm tra kiến thức đạt 96.0 điểm. Việc bạn tự sửa được lỗi deadlock ở worker pool nhờ chạy go test -race là một thành quả rất đáng khích lệ.
- **Tuần 1 — Nút thắt:** Điểm nghẽn chính trong tuần qua là bạn vẫn còn 1 nhiệm vụ quá hạn chưa xử lý (như bài gRPC bị trễ tối thứ Sáu), và thời lượng 468 phút vẫn chưa chạm mốc 600 phút theo kế hoạch ban đầu. Ngoài ra, hiện tại chưa có dữ liệu về tỷ lệ thực hiện cam kết từ kỳ trước cũng như phần chia sẻ khó khăn của bạn để có thể hỗ trợ sát sao hơn.
- **Tuần 1 — Đề xuất:** Để tuần tới học tập nhẹ nhàng và hiệu quả hơn, bạn hãy ưu tiên giải quyết dứt điểm 1 nhiệm vụ đang quá hạn ngay đầu tuần, đồng thời tiếp tục duy trì đà tiến bộ với mục tiêu học tối thiểu 515 phút.
- **Tuần 2 — Điểm mạnh:** Bạn đã hoàn thành 6 phiên học (552 phút / 600 phút kế hoạch).
- **Tuần 2 — Nút thắt:** Hiện tại hệ thống không ghi nhận điểm nghẽn nổi bật nào trong quá trình học của bạn, và bạn cũng không có nhiệm vụ nào bị quá hạn. Tuy nhiên, trong phần phản tư tuần này bạn chưa chia sẻ thêm về những khó khăn gặp phải. Ngoài ra, dù mức độ thành thạo chung rất cao, khái niệm có mức thành thạo thấp nhất hiện tại là 'Go Memory Model', bạn có thể lưu ý ôn tập nhẹ lại nội dung này nếu thấy cần thiết.
- **Tuần 2 — Đề xuất:** Học tối thiểu 600 phút trong kỳ tới.

### 6. Tầng 5 — Phản tư Tháng (Monthly Review)
- **Điểm mạnh:** Tháng vừa qua bạn đã duy trì nhịp học rất ấn tượng với tổng thời lượng 2040 phút trên mục tiêu 2400 phút, đạt tỷ lệ bám sát kế hoạch 85.7% qua 24/28 nhiệm vụ hoàn thành. Thời lượng học tăng 42.9% so với kỳ trước (1428 phút), cho thấy sự bứt phá rõ rệt. Bạn cũng giữ vững 100.0% cam kết đánh giá hàng tuần (2 lần) và đạt kết quả kiểm tra kiến thức cột mốc xuất sắc với 96.0 điểm. Mức độ thành thạo trung bình đạt 96.2% trên 5 khái niệm, đúng như cảm nhận tự tin của bạn khi tự thực hành lab.
- **Nút thắt:** Tháng này không có điểm nghẽn nổi bật nào và bạn cũng không để tồn đọng nhiệm vụ quá hạn nào. Tuy nhiên, hệ thống ghi nhận đang thiếu dữ liệu về tỷ lệ thực hiện các hành động cải thiện từ kỳ trước, và số nhiệm vụ ôn tập bổ sung hoàn thành là 0. Ngoài ra, khái niệm có mức thành thạo thấp nhất hiện tại là Go Memory Model, bạn có thể lưu ý thêm để củng cố vững chắc hơn.
- **Đề xuất:** Để tiếp tục đà tăng trưởng ở tháng tới, bạn hãy đặt mục tiêu đạt tối thiểu 2244 phút học tập. Bên cạnh việc duy trì thực hành lab hiệu quả như hiện tại, bạn nên dành thêm một chút thời gian ôn lại khái niệm Go Memory Model và theo dõi sát sao việc thực hiện các hành động đề xuất để có dữ liệu đánh giá đầy đủ hơn.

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
- **Tiêu đề:** Human Biochemistry: Cellular Metabolism, Bioenergetics & Enzyme Regulation
- **Mô tả:** Learn foundational human cellular metabolism in 5 weeks using focused 25-minute micro-sessions: ATP bioenergetics and enzyme kinetics, glycolysis and gluconeogenesis regulation, pyruvate dehydrogenase and the citric acid (Krebs) cycle, oxidative phosphorylation, and lipid/amino acid integration.
- **Trình độ:** BEGINNER | **Thời hạn:** 2026-12-14 → 2027-01-18 | **Phiên tối ưu:** 25 phút

### 2. Tầng 1 — Cột mốc (Milestones)
- **#1 Năng lượng học ATP và Phản ứng Oxy hóa-Khử** (210 phút) — Outcomes: Tính biến thiên năng lượng tự do và ghép cặp phản ứng.; Phân biệt vai trò mang điện tử của NADH và FADH2.
- **#2 Động học Enzyme và Cơ chế Điều hòa** (210 phút) — Outcomes: Xác định Km, Vmax và phân biệt ức chế cạnh tranh.; Giải thích điều hòa dị lập thể và cộng hóa trị.
- **#3 Đường phân và Tân tạo đường: Enzyme Giới hạn** (300 phút) — Outcomes: Vẽ 10 bước đường phân và tính ATP/NADH.; Xác định enzyme giới hạn và điều hòa bởi Insulin/Glucagon.; Phân biệt ba bước rẽ nhánh trong tân tạo đường.
- **#4 Phức hợp Pyruvate Dehydrogenase và Chu trình Krebs** (270 phút) — Outcomes: Nêu các đồng yếu tố và điều hòa PDH.; Tính đúng NADH, FADH2, GTP mỗi vòng Krebs.; Xác định điểm kiểm soát dị lập thể chu trình Krebs.
- **#5 Chuỗi Vận chuyển Electron và Phosphoryl hóa Oxy hóa** (270 phút) — Outcomes: Theo dõi đường đi electron từ NADH/FADH2 tới O2.; Giải thích cơ chế hóa thẩm thấu của ATP synthase.; Phân tích tác động chất ức chế và tách cặp.
- **#6 Tích hợp Lipid, Axit Amin và Ca Lâm sàng** (300 phút) — Outcomes: Liên kết beta-oxy hóa axit béo và chu trình Krebs.; Nắm vững trao đổi amin và chu trình urê.; Giải quyết ca lâm sàng thiếu hụt enzyme chuyển hóa.

### 3. Tầng 2 — Nhiệm vụ & Học liệu mẫu (Tasks & Resources)
- `[THEORY]` **Lý thuyết Năng lượng tự do Gibbs, Thủy phân ATP và Cặp Oxy hóa-Khử** (75 phút, ngày `2026-12-14`) — Tiêu chí: Tóm tắt được công thức ΔG, vẽ sơ đồ chu trình ATP-ADP và bảng so sánh NADH/FADH2 trong 2-3 phiên học ngắn 25 phút.
- `[PRACTICE]` **Thực hành tính toán ΔG và ghép cặp phản ứng sinh hóa** (75 phút, ngày `2026-12-16`) — Tiêu chí: Giải thích và làm đúng 4 bài tập tính ΔG và ghép cặp phản ứng.
- `[REVIEW]` **Ôn tập chủ động: Sơ đồ chu trình ATP và Cặp khử NADH/FADH2** (60 phút, ngày `2026-12-18`) — Tiêu chí: Tự vẽ hoàn chỉnh sơ đồ chu trình ATP và nêu đúng điểm khác biệt giữa NADH và FADH2.
- `[THEORY]` **Lý thuyết Động học Michaelis-Menten, Ức chế và Điều hòa Enzyme** (75 phút, ngày `2026-12-19`) — Tiêu chí: Tóm tắt được công thức Michaelis-Menten, bảng so sánh thay đổi Km/Vmax theo từng loại ức chế và sơ đồ điều hòa dị lập thể/cộng hóa trị. | Học liệu: https://realpython.com/defining-your-own-python-function/
- `[PRACTICE]` **Thực hành Phân tích Đồ thị Lineweaver-Burk và Bài tập Điều hòa** (75 phút, ngày `2026-12-21`) — Tiêu chí: Hoàn thành ít nhất 5 bài tập phân tích đồ thị Lineweaver-Burk và 3 tình huống điều hòa enzyme với độ chính xác >= 85%. | Học liệu: https://realpython.com/defining-your-own-python-function/
- `[REVIEW]` **Ôn tập Chủ động: Sơ đồ hóa Động học & Điều hòa Enzyme** (60 phút, ngày `2026-12-23`) — Tiêu chí: Tự vẽ lại không cần tài liệu sơ đồ Lineweaver-Burk cho ức chế cạnh tranh và giải thích trôi chảy cơ chế điều hòa cộng hóa trị. | Học liệu: https://realpython.com/defining-your-own-python-function/
- `[THEORY]` **Nắm vững lý thuyết 10 bước Đường phân và Tân tạo đường** (75 phút, ngày `2026-12-25`) — Tiêu chí: Liệt kê được tên 10 chất trung gian, 3 enzyme giới hạn và 4 enzyme đặc hiệu của tân tạo đường mà không cần nhìn tài liệu.
- `[PRACTICE]` **Thực hành tính ATP/NADH và phân tích điều hòa Insulin/Glucagon** (75 phút, ngày `2026-12-26`) — Tiêu chí: Hoàn thành bài tập tính cân bằng ATP/NADH cho 1 phân tử glucose và giải thích đúng 3 tình huống điều hòa Insulin/Glucagon.

### 4. Tầng 3 — Kiểm chứng Kiến thức (Prove Mode)
- **q1 (CONCEPTUAL):** Bằng lời của bạn, hãy giải thích bản chất của sự ghép cặp phản ứng thông qua thủy phân ATP. Tại sao một phản ứng sinh hóa có biến thiên năng lượng tự do (ΔG) dương vẫn có thể xảy ra trong tế bào khi được ghép cặp với quá trình thủy phân ATP?
- **q2 (EXAMPLE):** Hãy nêu một lỗi sai thường gặp khi so sánh vai trò mang điện tử của cặp NADH và FADH2, hoặc khi áp dụng công thức tính ΔG trong điều kiện tế bào, và trình bày cách khắc phục lỗi sai đó.
- **q3 (APPLICATION):** Giả sử phản ứng A -> B có ΔG°' = +15 kJ/mol được ghép cặp với phản ứng thủy phân ATP (ΔG°' = -30.5 kJ/mol). Hãy tính ΔG°' tổng của hệ và giải thích điều gì sẽ xảy ra với chiều hướng của phản ứng nếu nồng độ ATP trong tế bào bị suy giảm mạnh.
- **Đối chứng chấm điểm:** Bài chuẩn đạt `PASSED` (100/100) vs Bài hời hợt/sai đạt `NEEDS_REVIEW` (43/100).

### 5. Tầng 4 — Phản tư Tuần (Weekly Review)
- **Tuần 1 — Điểm mạnh:** Bạn đã hoàn thành 4 phiên học (295 phút / 360 phút kế hoạch).
- **Tuần 1 — Nút thắt:** Tuần này không có điểm nghẽn nào nổi bật. Tuy nhiên, tổng thời lượng học thực tế (295 phút) vẫn còn thiếu một chút so với mục tiêu 360 phút bạn đã đặt ra ban đầu. Ngoài ra, hiện hệ thống chưa có dữ liệu về tỷ lệ thực hiện các cam kết từ kỳ trước, và bạn cũng chưa ghi nhận thêm khó khăn cụ thể nào trong phần phản tư tuần này.
- **Tuần 1 — Đề xuất:** Học tối thiểu 325 phút trong kỳ tới.
- **Tuần 2 — Điểm mạnh:** Tuần này bạn đã duy trì phong độ rất ổn định và bám sát kế hoạch với tỷ lệ hoàn thành 80.0% (4/5 nhiệm vụ, đạt 324/360 phút). Thời lượng học tăng 9.8% so với tuần trước (295 phút), không có nhiệm vụ nào quá hạn. Đặc biệt, mức độ thành thạo trung bình của bạn đạt 100.0% trên cả 4 nội dung, bài kiểm tra kiến thức cũng đạt điểm tuyệt đối 100.0. Việc bạn tự vẽ lại được toàn bộ chu trình TCA và gradient proton từ trí nhớ cho thấy sự tiến bộ rất vững chắc mỗi ngày. Về cam kết kỳ trước, bạn đã hoàn thành tốt mục tiêu hoàn thành đầy đủ các nhiệm vụ đã lên kế hoạch.
- **Tuần 2 — Nút thắt:** Tỷ lệ tuân thủ kế hoạch đạt 80.0%.
- **Tuần 2 — Đề xuất:** Để tiếp tục đà tiến bộ ổn định này, tuần tới bạn hãy hướng tới mục tiêu học tối thiểu 356 phút. Bạn có thể chia nhỏ thời lượng này vào các buổi học đều đặn trong tuần, tiếp tục duy trì thói quen tự kiểm tra kiến thức từ trí nhớ và dành thêm một chút thời gian để rà soát lại các hành động đã đề ra.

### 6. Tầng 5 — Phản tư Tháng (Monthly Review)
- **Điểm mạnh:** Tháng vừa qua bạn đã có một bước tiến rất đáng khích lệ với tổng thời lượng học đạt 1238 phút, tăng 22.0% so với mức 1015 phút của kỳ trước. Bạn đã hoàn thành 15 trên 18 nhiệm vụ với tỷ lệ tuân thủ kế hoạch đạt 83.3% và không để tồn đọng nhiệm vụ quá hạn nào. Đặc biệt, mức độ thành thạo trung bình đạt 100.0% ở cả 4 khái niệm và bài kiểm tra kiến thức cột mốc cũng đạt điểm tuyệt đối 100.0. Việc duy trì các phiên học ngắn hàng ngày như bạn chia sẻ thực sự đã phát huy hiệu quả rõ rệt.
- **Nút thắt:** Nhìn chung tháng này không có điểm nghẽn nổi bật nào. Tuy nhiên, tỷ lệ giữ cam kết nhìn lại hàng tuần mới đạt 50.0% (với 2 lần tổng kết tuần). Ngoài ra, hiện hệ thống đang thiếu dữ liệu về tỷ lệ thực hiện các hành động đề xuất của kỳ trước nên chưa thể đánh giá mức độ bám sát mục tiêu cũ.
- **Đề xuất:** Để tiếp tục đà tăng trưởng trong tháng tới, bạn hãy đặt mục tiêu học tối thiểu 1362 phút. Chiến lược điều chỉnh quan trọng nhất là duy trì thói quen tổng kết hàng tuần đều đặn hơn để giữ nhịp độ ổn định và kịp thời điều chỉnh lịch học khi cần.

### Phiếu Chấm Điểm (1–5)
| Tầng | Tiêu chí trọng tâm | Điểm (1–5) | Lỗi sư phạm nghiêm trọng (nếu có) |
|---|---|---|---|
| Tầng 1 | Cột mốc (B1.1–B1.4) | ___ | |
| Tầng 2 | Nhiệm vụ, Học liệu & Lịch (B2.1–B2.6) | ___ | |
| Tầng 3 | Kiểm chứng Kiến thức (B3.1–B3.4) | ___ | |
| Tầng 4 | Phản tư Tuần (B4.1–B4.4) | ___ | |
| Tầng 5 | Phản tư Tháng (B5.1–B5.4) | ___ | |

---
