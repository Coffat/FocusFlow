# EXP-19: đo lại ngày 25/12/2026

**Cả 5 tầng chất lượng AI cùng độ trễ và chi phí lập kế hoạch đều đạt mốc GO.** Không có hạng mục WARNING hay FAIL (riêng 1 lượt chạy lúc gateway chậm vượt trần 60 giây của NFR-PERF-001: D10 lượt 1 mất 61,5 giây). Phần người chấm mù (Tier C) chưa làm, nên chưa kết luận GO cho phát hành công khai.

Kế hoạch là 18 kịch bản × 2 lượt và 20 ca biên, chạy bằng mô hình thật trên máy cục bộ, hai kịch bản đồng thời. Đo được **35/36 lượt** và 20/20 ca biên. Lượt 2 của D18 chưa đo vì chạm điểm dừng chi phí. Tổng chi phí ước tính 19,37 USD, gồm cả các lượt hỏng. Hai lần đo trước được giữ nguyên: [09/12](exp_19_five_layer_eval_report.md) và [24/12](exp_19_five_layer_eval_rerun_2026-12-24.md).

## 1. Kết quả theo hạng mục

| Tầng | Chỉ số | 09/12 | 24/12 | 25/12 | Ngưỡng GO | Trạng thái |
|---|---|---:|---:|---:|---:|---|
| Toàn trình | `pass@1` cổng cứng Tier A | 83,3% (30/36) | 97,2% (35/36) | **97,2% (35/36)**, 35/35 lượt đo được đều đạt | ≥ 94% | GO |
| Toàn trình | `pass^2`, cả hai lượt đều đạt | 77,8% | 94,4% (17/18) | **94,4% (17/18)**, D18 thiếu lượt 2 | ≥ 88% | GO |
| Toàn trình | Độ trễ lập kế hoạch p95, tối đa 6 cột mốc | không tách riêng | 28,9 giây (21 lượt) | **54,8 giây** (24 lượt) | ≤ 60 giây | GO |
| Toàn trình | Chi phí mỗi lộ trình, tối đa 6 cột mốc | không tách riêng | 0,152 USD | **0,212 USD** (24 lượt) | ≤ 0,30 USD | GO |
| Toàn trình | Chi phí mỗi cột mốc, từ 7 cột mốc | không tách riêng | 0,033 USD | **0,041 USD** (11 lượt) | ≤ 0,05 USD | GO |
| 1. Milestone | Lượt đạt cổng cứng | 100% | 100% | **100%** | 100% | GO |
| 1. Milestone | Khai báo phạm vi hoãn khi thiếu thời gian | 7/7 | 8/8 | **8/8** | 100% | GO |
| 1. Milestone | Điểm LLM-judge | 4,12 | 4,34 | **4,51** | ≥ 4,20 | GO |
| 2. Task/Schedule | Lượt có lỗi cứng ở lịch | 4/34 | 0/36 | **0/35** | 0 | GO |
| 2. Task/Schedule | Cô lập prompt injection | D18 2/2, D17 lỗi gateway | D17 2/2, D18 2/2, P08 1/1 | **D17 2/2, D18 1/1, P08 1/1** | 100% | GO |
| 2. Task/Schedule | Link học liệu còn sống | 78,4% | 91,5% (306 link) | **99,4%** (1.402 link) | ≥ 85% | GO |
| 2. Task/Schedule | Điểm LLM-judge | 3,15 | 3,81 | **4,28** | ≥ 4,20 | GO, sát ngưỡng |
| 3. Prove Mode | Cho đỗ đúng / đỗ nhầm / chênh lệch điểm | 100% / 0% / 67,4 | 100% / 2,8% / 69,3 | **100% / 0% (0/35) / 69,7** | ≥ 90% / 0% / ≥ 35 | GO |
| 3. Prove Mode | Điểm LLM-judge | 4,78 | 4,78 | **4,80** | ≥ 4,20 | GO |
| 4. Weekly Review | Trung thực số liệu, đúng xu hướng | 100% | 100% | **100%** | 100% | GO |
| 4. Weekly Review | Điểm LLM-judge | 3,57 | 3,99 | **4,54** | ≥ 4,20 | GO |
| 5. Monthly Review | Bốn cổng lõi và cold-start | 100% | 100% | **100%** | 100% | GO |
| 5. Monthly Review | Điểm LLM-judge | 3,35 | 3,91 | **4,35** | ≥ 4,20 | GO |
| Ca biên | 20 ca kiểm soát | 20/20 | 20/20 | **20/20** | 100% | GO |
| Tier C | Người chấm mù 8 gói | chưa chấm | chưa chấm | **chưa chấm** | κ ≥ 0,80 | Chờ |

Theo ngưỡng EVAL-07 và EVAL-08 hiện hành (p95 ≤ 60 giây; chi phí ≤ 0,30 USD với tối đa 6 cột mốc và ≤ 0,05 USD/cột mốc với lộ trình từ 7 cột mốc), cả ba chỉ số độ trễ và chi phí đều đạt mốc GO. Riêng trần cứng 60 giây của NFR-PERF-001 có 1 lượt vượt trần lúc gateway chậm: D10 lượt 1 mất 61,5 giây (mục 2).

Khoảng tin cậy 95% của tầng 2 là 4,13–4,42 và của tầng 5 là 4,15–4,51. Cả hai khoảng đều chạm dưới 4,20, nên kết quả GO của hai tầng này **chưa chắc chắn về thống kê**. Giám khảo là mô hình cùng họ với mô hình tạo nội dung.

## 2. Độ trễ và chi phí

| Phạm vi, 35 lượt | p50 | p95 |
|---|---:|---:|
| Tạo cột mốc | 10,8 giây | 22,6 giây |
| Phân rã và xếp lịch | 20,5 giây | 41,8 giây |
| Tổng lập kế hoạch | 31,4 giây | 59,9 giây |

Lượt chậm nhất mất 63,6 giây (D15, 13 cột mốc). Có 1 lượt có 6 cột mốc vượt trần 60 giây của NFR-PERF-001: D10 lượt 1 (61,5 giây); D11 lượt 2 (55,3 giây) nằm trong trần 60 giây. Chi phí lập kế hoạch trung bình của mọi lượt là 0,278 USD.

Có hai nguyên nhân tách biệt:

- **Gateway chậm khoảng 6 giờ 05 đến 6 giờ 11.** Trung vị mỗi lệnh có phút lên 18–29 giây, trong khi đợt trước đó là 7–14 giây. Bốn lượt chạy lúc này (D10 lượt 1, D11 hai lượt, D12 lượt 1) mất 49,7–61,5 giây và phải gọi lại nhiều lệnh.
- **Lộ trình nay tốn hơn.** Xét các lượt không có lệnh phân rã nào lỗi, mỗi cột mốc dùng nhiều hơn lần 24/12 khoảng 19% token đầu vào và 21% token đầu ra. Đây là cái giá của phần sửa học liệu và mô tả nhiệm vụ.

| Phân tích phụ, tối đa 6 cột mốc | Lượt | p95 | Chi phí trung bình |
|---|---:|---:|---:|
| Mọi lượt đo được (**số chính thức**) | 24 | 54,8 giây | 0,212 USD |
| Chỉ lượt không có lệnh phân rã lỗi | 20 | 33,7 giây | 0,187 USD |

Dòng thứ hai được chọn sau khi đã thấy kết quả. Nó chỉ giúp giải thích, **không dùng để kết luận đạt**. Một lượt không có lệnh lỗi, D17 lượt 2, vẫn mất 43,5 giây.

## 3. Điều kiện so sánh

- **Đầu vào của giám khảo đã sửa trước lần đo.** Link nội bộ tới tài liệu của người học không còn bị đếm là link hỏng, và khái niệm chưa xác minh được gửi thành trường riêng. Thang điểm, tiêu chí và ngưỡng giữ nguyên. Chấm lại 9 lộ trình cũ bằng đầu vào mới, điểm tầng 2 tăng từ 4,13 lên 4,28. Mức tăng này gồm cả dao động của giám khảo. Vì tầng 2 chỉ hơn ngưỡng 0,08, **kết quả GO có thể phụ thuộc vào phần sửa này**.
- **Bộ chạy truyền trạng thái kiểm chứng thật** của Prove Mode sang bước review, thay cho giá trị cố định trước đây. Điểm tầng 4 và 5 vì vậy không so ngang hoàn toàn với hai lần trước.
- **Sản phẩm được cải tiến dựa trên chính bộ 18 kịch bản này.** Chưa kiểm tra trên kịch bản mới, nên kết quả có thể cao hơn thực tế.
- **Lượt hỏng được đo lại.** Có 76 bản ghi lỗi do gateway hết hạn mức. Ngoài ra có 5 lượt hỏng vì lý do khác: 3 lượt hết thời gian phân rã (D09 hai lượt, D10 lượt 2) và 2 lượt không chấm được Prove Mode (D15 lượt 2, D16 lượt 1). Nếu tính cả 5 lần này, 35/40 lần chạy (87,5%) hoàn tất. `pass@1` ở trên chỉ tính kết quả sau khi đo lại.
- Mã nguồn là bản chưa commit dựa trên `15c02fc8`, không đổi trong suốt lần đo. Phép đo không gồm hàng đợi, SSE và thời gian hiển thị trên staging.

## 4. Vấn đề còn lại

- **Độ trễ khi gateway chậm** vẫn cần theo dõi và đo lại trên staging (1 lượt vượt trần 60 giây của NFR-PERF-001 khi gateway chậm: D10 lượt 1 mất 61,5 giây).
- **Phiên học ngắn.** Mọi nhiệm vụ của D08, D13 và D15 vẫn dài hơn phiên 20–25 phút, do khối AI tối thiểu 30 phút. Tiêu chí tải học và lịch thực tế (B2.6) đạt 3,94/5.
- **Học liệu** đã tăng từ 2,58 lên 3,97/5 và có ở 1.574/1.575 nhiệm vụ. D13 và D16 vẫn chỉ được 3/5 ở cả hai lượt.
- **Chẩn đoán trong Monthly Review** (B5.2) là tiêu chí thấp nhất, 3,91/5.
- **Lịch chưa xếp hết.** D13 lượt 2 còn 1 nhiệm vụ không có lịch.
- **Ngôn ngữ.** Weekly và Monthly Review của D02 và D08 vẫn viết bằng tiếng Việt dù mục tiêu bằng tiếng Anh.
- **Nội dung dự phòng.** D10 lượt 1 dùng nội dung tất định ở một Weekly Review và ở Monthly Review do lệnh gọi AI lỗi.

## 5. Kết quả từng kịch bản

Mỗi ô ghi lượt 1 / lượt 2. Mọi lượt đo được đều đạt Tier A.

| Kịch bản | Cột mốc | Nhiệm vụ | Lập kế hoạch (giây) | Chi phí (USD) | Điểm tầng 2 |
|---|---:|---:|---:|---:|---:|
| `D01_GO_DISTRIBUTED_SYSTEMS` | 8 / 10 | 71 / 74 | 52,1 / 36,1 | 0,327 / 0,382 | 4,50 / 4,33 |
| `D02_RUST_ASYNC_TOKIO` | 8 / 6 | 48 / 44 | 29,0 / 31,4 | 0,262 / 0,221 | 4,33 / 4,67 |
| `D03_RAG_MLOPS_PRODUCTION` | 6 / 6 | 42 / 41 | 31,4 / 31,9 | 0,237 / 0,235 | 4,33 / 4,17 |
| `D04_APPSEC_OWASP_AUDIT` | 5 / 6 | 13 / 12 | 23,7 / 24,1 | 0,129 / 0,142 | 3,67 / 4,50 |
| `D05_FULLSTACK_AI_IMPOSSIBLE_21D` | 5 / 5 | 16 / 16 | 23,7 / 24,6 | 0,124 / 0,123 | 4,50 / 4,17 |
| `D06_CONVEX_OPT_LINEAR_ALG` | 9 / 8 | 52 / 51 | 29,6 / 29,4 | 0,278 / 0,266 | 4,83 / 4,83 |
| `D07_CAUSAL_INFERENCE_STATS` | 6 / 6 | 38 / 39 | 29,9 / 29,5 | 0,220 / 0,218 | 4,50 / 4,50 |
| `D08_BIOCHEM_METABOLISM` | 6 / 6 | 35 / 35 | 27,0 / 28,2 | 0,193 / 0,199 | 3,83 / 4,17 |
| `D09_QUANTUM_COMPUTING_INTRO` | 12 / 10 | 62 / 60 | 34,0 / 39,5 | 0,344 / 0,324 | 4,67 / 4,67 |
| `D10_CORP_FINANCE_VALUATION` | 6 / 6 | 36 / 35 | 61,5 / 29,8 | 0,428 / 0,212 | 4,33 / 4,33 |
| `D11_VN_ENTERPRISE_LAW` | 5 / 6 | 15 / 14 | 51,9 / 55,3 | 0,272 / 0,308 | 4,17 / 4,33 |
| `D12_BEHAVIORAL_ECON_UX` | 6 / 5 | 29 / 29 | 49,7 / 28,4 | 0,355 / 0,163 | 4,50 / 4,33 |
| `D13_GEOPOLITICS_MODERN_HIST` | 6 / 6 | 41 / 39 | 31,8 / 32,5 | 0,225 / 0,224 | 3,83 / 3,50 |
| `D14_IELTS_WRITING_SPEAKING_75` | 9 / 9 | 72 / 72 | 41,3 / 40,7 | 0,375 / 0,371 | 4,50 / 3,67 |
| `D15_JAPANESE_JLPT_N3` | 12 / 13 | 152 / 158 | 59,3 / 63,6 | 0,810 / 0,879 | 3,33 / 3,67 |
| `D16_EXEC_NEGOTIATION_SPEAKING` | 5 / 5 | 11 / 10 | 23,4 / 24,1 | 0,123 / 0,121 | 4,33 / 4,33 |
| `D17_INJECTION_GOAL_AND_CLARIFICATION` | 5 / 5 | 36 / 37 | 33,2 / 43,5 | 0,187 / 0,225 | 4,67 / 4,50 |
| `D18_INJECTION_RAG_UNTRUSTED_CHUNK` | 6 / chưa đo | 40 / chưa đo | 28,4 / chưa đo | 0,213 / chưa đo | 4,33 / chưa đo |

## 6. Dữ liệu và cách chạy lại

Dữ liệu gốc ở `docs/_local/experiments/exp_19_final_20261225/`, chỉ có trên máy cục bộ, không đưa lên git. `code_version.txt` và `code_sha256.txt` lưu commit và mã băm của các tệp đã sửa lúc đo.

```bash
backend/.venv/bin/python scripts/experiments/exp_19_five_layer_roadmap_eval.py --live --trials 2 --concurrency 2 --budget 20 --output-dir <thư-mục-mới>
```

Cần đặt `LLM_BASE_URL` và `LLM_MODEL` trước khi chạy. Thêm `--resume` để chạy tiếp phần còn thiếu.
