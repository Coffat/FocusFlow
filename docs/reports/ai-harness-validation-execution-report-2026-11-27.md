# Báo cáo thực thi kiểm chứng AI Harness FocusFlow

**Ngày:** 27/11/2026  
**Trạng thái:** Thực thi một phần; chưa đủ điều kiện chạy thí nghiệm xác nhận  
**Kế hoạch gốc:** [`docs/plans/ai-harness-effectiveness-validation-plan.md`](../plans/ai-harness-effectiveness-validation-plan.md)  
**Phạm vi yêu cầu:** Kiểm tra cá nhân hóa Learner Model; giá trị của critic/judge đối với milestone/task; giá trị vận hành của gateway capability probe.

## 1. Kết luận điều hành

Chưa có bằng chứng thực nghiệm để kết luận rằng FocusFlow **thực sự làm người học tiến bộ hơn** nhờ personalization, hoặc rằng critic/judge **làm roadmap/task tốt hơn đủ để bù chi phí**. Cũng chưa đo được gateway probe có bắt mismatch hữu ích với chi phí/độ trễ chấp nhận được hay không.

Kiểm tra mã nguồn hiện tại xác nhận có các đường dữ liệu và nhánh thực thi tương ứng: learner memory/mastery được tải vào các luồng planning; task pipeline có deterministic Tier 1/2, dual critics và Tier 3 judge; startup có capability probe. Đây là bằng chứng về **tính hiện diện của cơ chế**, không phải bằng chứng hiệu quả đầu ra.

Thí nghiệm xác nhận không thể chạy trong môi trường hiện tại: cấu hình runtime Python không tải được do thiếu dependency (`ModuleNotFoundError`); Docker API trả `permission denied`; không có gateway/model credentials trong các biến môi trường được kiểm tra. Không có bộ rater độc lập được cung cấp. Do đó không gọi LLM, không phát sinh chi phí gateway, không ghi dữ liệu vào learner thật và không tuyên bố uplift.

## 2. Những gì đã thực thi

| Hạng mục | Kết quả | Cơ sở |
|---|---|---|
| Đóng băng nhận dạng source | Hoàn tất | HEAD `6754dd40e9426be87d80caae302004f3c48d9a08`; SHA-256 của `git diff --binary` tại thời điểm kiểm tra: `f91202b5b0acf32a5e169ecf601cca08e1619c7d52ad0bc85ec217d7459ddfaa` |
| Kiểm tra điều kiện gateway | Bị chặn trước kết nối | Các biến môi trường `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_GATEWAY_URL`, `LLM_GATEWAY_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` đều không được đặt. Đây không loại trừ cấu hình trong file ngoài môi trường; không đọc/hiển thị secret từ file cấu hình. |
| Kiểm tra khả năng dựng sandbox | Bị chặn | `docker ps` trả `permission denied` khi kết nối Docker socket. |
| Kiểm tra load runtime settings | Bị chặn | Import `src.shared_kernel.config.get_settings` thất bại với `ModuleNotFoundError`; không cài package trong lần kiểm tra này. |
| Rà soát source paths | Hoàn tất ở mức source-only | Các đường context, review và probe nêu tại mục 3. Không mở, dùng, hoặc chạy test/eval cũ. |
| Human rating / learner study | Chưa thực hiện | Cần ít nhất hai người chấm độc lập; learner outcome cần người tham gia, consent, cỡ mẫu và đánh giá trễ. |

Working tree có nhiều thay đổi chưa commit tại thời điểm chụp. Vì vậy hash diff chỉ nhận diện trạng thái được rà soát, không phải snapshot sạch để tái chạy. Không sửa source code sản phẩm trong lần thực thi này.

## 3. Kết quả rà soát theo câu hỏi

### 3.1. Harness có thật sự cá nhân hóa không?

**Phát hiện về wiring:**

- `harness_support.py` đọc `learner_memory_enabled`; khi bật và có port thì lấy memory và concept mastery; giới hạn mặc định lần lượt 8 và 12. Snapshot audit lưu số lượng memory/mastery/RAG chunks, không lưu giá trị PII.
- Cả clarification, milestone planning và proposal generation gọi context loader; task decomposer chuyển memory/mastery sang context builder. Tham chiếu: `backend/src/planning/application/services/harness_support.py:39-65`; `backend/src/planning/application/use_cases/clarification_use_cases.py:1017-1044`; `backend/src/planning/application/use_cases/milestone_use_cases.py:268-304`; `backend/src/planning/application/use_cases/proposal_generation_use_cases.py:483-579`; `backend/src/planning/application/services/milestone_scoped_decomposer.py:1163-1195,1260-1279`.
- Retrieval memory loại `REJECTED` nhưng trong query được đọc không thấy điều kiện loại stale/low-confidence; sắp theo confidence rồi `updated_at`. Đây là dấu hiệu cần đo riêng khả năng xử lý memory sai/cũ, chưa đủ để kết luận memory nào thực sự được đưa vào prompt ở từng run. Tham chiếu: `backend/src/account/infrastructure/adapters/learner_profile_query_adapter.py:63-104`.
- Code cập nhật mastery đang blend điểm cũ 40% và điểm mới 60%, tăng evidence count; cơ chế này cho thấy trạng thái có thể thay đổi theo evidence, nhưng chưa cho biết điểm mastery được hiệu chuẩn tốt hay dự báo học tập chính xác. Tham chiếu: `backend/src/account/infrastructure/adapters/learner_profile_query_adapter.py:203-239`.

**Kết luận:** Có cơ chế personalization ở mức luồng dữ liệu, nhưng chưa xác nhận nội dung signal được áp dụng đúng, đúng hướng, hoặc làm tăng kiến thức/retention. Chỉ khác biệt output giữa hai prompt không đủ chứng minh người học học tốt hơn.

### 3.2. Critics/judge có cải thiện milestone/task không?

- Milestone path chạy Tier 1 trước; khi hợp lệ mới xét dual critics, có thể bỏ qua critic khi ngân sách thời gian thấp, và có thể retry nếu có violation. Tham chiếu: `backend/src/planning/application/use_cases/milestone_use_cases.py:389-500`.
- Task path chạy deterministic Tier 1/2 trước, sau đó dùng dual critics và judge theo điều kiện ngân sách/flag. Khi critic và judge cùng đủ điều kiện, code chạy song song. Judge không phải lúc nào cũng được gọi: còn phụ thuộc `enable_tier3_judge`, remaining budget và logic bên trong judge. Tham chiếu: `backend/src/planning/application/services/milestone_scoped_decomposer.py:1721-1758,1777-1885`.
- Giá trị có thể đến từ việc phát hiện lỗi, sửa lỗi, hoặc giảm lỗi nghiêm trọng; nhưng cũng có thể tạo false positive, sửa xấu output, timeout, hoặc tăng chi phí/độ trễ. Không thể xác định dấu của hiệu ứng chỉ từ call graph.
- Config defaults hiện có timeout pipeline 55s, decomposer 36s, critic 15s, arbiter 14.5s, judge 12s; các giá trị thực dùng có thể override. Tham chiếu: `backend/src/shared_kernel/config.py:194-224`.

**Kết luận:** Có thêm lớp review AI và có cơ chế skip theo ngân sách, nhưng chưa có phép so sánh paired output, chấm mù, false-positive rate, repair success, timeout/cost thực tế. Chưa thể đề xuất giữ hay tắt critic/judge dựa trên hiệu quả.

### 3.3. Gateway probe có đáng chi phí không?

- Probe chỉ hoạt động khi provider là Gemini, base URL và low model đã cấu hình; nếu thiếu, trả `AI_PROVIDER_NOT_CONFIGURED` mà không chạy probe. Tham chiếu: `backend/src/shared_kernel/infrastructure/external_ai/litellm_adapter.py:1411-1438`.
- Cold probe thực hiện model listing (nếu lấy được), một request schema JSON và một request low-thinking; cache theo process/model/config giúp warm call có thể tránh gọi lại. Tham chiếu: `litellm_adapter.py:1440-1486,1487-1537,1549-1565`.
- Probe đối chiếu schema detected với cấu hình, token thinking, model ID và danh sách model; có thể phát hiện mismatch vận hành. Tuy nhiên probe thành công không chứng minh schema enforcement trên mọi schema ứng dụng, cũng không đánh giá chất lượng milestone/task. Entry point nằm ở startup (`backend/src/main.py:105-130`).

**Kết luận:** Mã cho thấy probe có thể thêm nhiều request lúc cold start và có cache theo process. Chưa đo số request/latency/cost thực tế hoặc false-safe/false-alarm của capability detection; không thể kết luận đang lãng phí hay đáng giữ.

## 4. Phân loại độ chắc chắn

| Mệnh đề | Mức bằng chứng hiện có | Kết luận được phép |
|---|---|---|
| Learner memory/mastery được tải vào planning paths | Source inspection | Đường dữ liệu tồn tại |
| Dữ liệu ấy có làm roadmap/task cá nhân hóa đúng | Chưa có output mới được chấm độc lập | Chưa kết luận |
| Personalization làm người học học tốt hơn | Chưa có randomized learner study, pre/post/retention | Chưa kết luận |
| Critics/judge được gọi ở một số trường hợp | Source inspection | Cơ chế tồn tại, có skip theo budget/flag |
| Critics/judge nâng chất lượng cuối | Chưa có paired replay + human rating | Chưa kết luận |
| Gateway probe gửi thêm request khi cold và có cache | Source inspection | Hành vi thiết kế hiện tại |
| Probe giảm lỗi vận hành nhiều hơn chi phí nó tạo | Chưa có gateway canary/telemetry | Chưa kết luận |

Không dùng các test/eval cũ, kết quả test suite, screenshot cũ hoặc nhận xét của model làm ground truth trong báo cáo này.

## 5. Những phần của plan còn bị chặn

| Phase | Trạng thái | Điều kiện còn thiếu |
|---|---|---|
| 0 — Snapshot/preregistration | Một phần | Chưa có working tree sạch/bất biến; cần xác nhận baseline SRS vì bản được trỏ là `srs-v1.3.md` nhưng nội dung version không đồng nhất theo phát hiện trong plan. |
| 1 — Recorder integrity | Chưa chạy | Cần cài dependency/runtime trong môi trường cô lập và tạo recorder riêng cho experiment; chưa xác nhận completeness bằng run mới. |
| 2 — Dataset/rubric pilot | Chưa chạy | Chưa có dataset mới đã khóa, pilot outputs hoặc hai raters. |
| 3 — Critics/judge ablation | Bị chặn | Cần provider/gateway sandbox, quota cap, batch size đã duyệt và human rating. |
| 4 — Personalization ablation | Bị chặn | Cần sandbox state/cache riêng cho mỗi arm, synthetic profiles và provider; learner study còn cần consent/cỡ mẫu. |
| 5 — Gateway study | Bị chặn | Cần gateway URL/credentials trong môi trường an toàn và quota/chi phí giới hạn. |
| 6 — Product decision | Chưa thể | Không có kết quả confirmatory, CI hoặc cost/latency measurement. |

## 6. Đề xuất tiếp tục thực thi

1. Tạo worktree sạch/đóng băng commit và patch cần đánh giá; xác nhận SRS version có hiệu lực.
2. Bật sandbox riêng với synthetic data, gateway/model cố định, cache/quota tách biệt và ngân sách hard cap; không trỏ tới production DB/gateway.
3. Tạo dataset mới theo plan, trước tiên pilot nhỏ, dùng pilot chỉ để ước lượng variance/cost và khóa rubric/statistics trước confirmatory set.
4. Chạy ablation riêng cho personalization, milestone critics, task critics/judge và gateway probe; lưu initial/final output, mọi timeout, retries, token/cost/latency.
5. Chấm blind bởi hai reviewer; chỉ sau A1 mới quyết định có đáng tổ chức learner study để đo kiến thức/retention hay không.

Không nên thay feature flags dựa trên báo cáo source-only này. Mọi kết luận sản phẩm lúc này phải giữ trạng thái **chưa được kiểm chứng bằng thực nghiệm**.

## 7. Phụ lục: lệnh/kiểm tra đã thực hiện

- Đọc kế hoạch nghiên cứu mới và source code liên quan; không đọc test/eval cũ.
- `git rev-parse HEAD` và `git diff --binary | shasum -a 256` để ghi nhận snapshot nhận diện.
- Kiểm tra presence-only của biến môi trường gateway/model; không in giá trị bí mật.
- `docker ps` chỉ để kiểm tra khả năng truy cập Docker daemon; thất bại do quyền socket.
- Thử import `get_settings` từ runtime backend; thất bại do thiếu Python dependency. Không cài dependency, không gọi LLM, không chạy pytest hay bộ test nào.

## 8. Bổ sung sau rà soát độc lập source hiện tại

Phần này rà lại các đường code trong working tree hiện tại để làm rõ cơ chế nào thực sự có thể tác động đầu ra. Đây vẫn là **source inspection**, không phải kết quả thí nghiệm. Snapshot lúc bổ sung: HEAD `6754dd40e9426be87d80caae302004f3c48d9a08`; SHA-256 của `git diff --binary` là `aa5d1f96df34782debee58dbc368234670ec93188ba088cb9f3599b4e11ac263`. Working tree còn nhiều thay đổi và file untracked; hash trên không bao gồm nội dung file untracked.

### 8.1. Learner Model: có personalization wiring, nhưng feedback loop còn hẹp

- `list_active_memory_items()` lọc `status != REJECTED`, vì vậy cả memory `PENDING` và `CONFIRMED` đều được trả về. `load_planning_harness_context_inputs()` chuyển toàn bộ kết quả đó vào `RoadmapContextBuilder.assemble_harness_context()`. Trong luồng clarification, code chỉ dùng memory `CONFIRMED` với confidence ≥ 0.7 để đánh dấu một chiều thông tin là đã biết, nhưng lượt tải context sau đó vẫn có thể đưa cả `PENDING` vào prompt. Đây là rủi ro dùng suy luận chưa được người học xác nhận làm dữ kiện cá nhân hóa. Tham chiếu: `backend/src/account/infrastructure/adapters/learner_profile_query_adapter.py:63-104`; `backend/src/planning/application/services/harness_support.py:58-65`; `backend/src/planning/application/use_cases/clarification_use_cases.py:924-928,1017-1044`.
- Feedback mastery được ghi rõ trong nhánh chấm Prove Mode đã xác minh; key hiện là `milestone:<milestone UUID>`, và điểm cũ/mới được trộn theo trọng số 40%/60%. Vì UUID milestone thay đổi giữa các roadmap, key này không phải một concept key ổn định để tự động chuyển kiến thức tương đương sang roadmap mới. Khi dựng context, truy vấn mastery lấy danh sách theo user và mới nhất, không lọc theo concept của goal hiện tại; do đó có thể đưa vào prompt mastery không liên quan. Tham chiếu: `backend/src/evaluation/application/use_cases/intelligence.py:543-578`; `backend/src/account/infrastructure/adapters/learner_profile_query_adapter.py:106-133,203-239`.
- Vì vậy, kết luận chính xác hiện tại là **có đưa tín hiệu riêng của người học vào prompt và có cập nhật một phần từ kết quả Prove Mode**, nhưng cơ chế hiện chưa chứng minh việc chọn/diễn giải tín hiệu luôn đúng, chưa cho thấy khả năng chuyển giao mastery giữa các roadmap, và chưa chứng minh người học đạt kiến thức/retention tốt hơn.

### 8.2. Critics/Judge: tác động và chi phí khác nhau giữa milestone và task

- **Milestone critic:** hai critic độc lập chạy song song; arbiter có thể chạy thêm khi critic bất đồng. Issue được đưa vào self-correction prompt nếu còn lượt thử và đủ ngân sách. Đây là chỗ hiện có đường tác động tới lần sinh milestone tiếp theo. Tuy vậy vẫn cần paired ablation để biết đầu ra sau sửa có tốt hơn hay chỉ khác đi.
- **Task critics:** trong mỗi lần phân rã milestone, có thể gọi hai critic song song; arbiter là lượt bổ sung có điều kiện. Khi bật Tier 3 và còn ngân sách, judge cũng chạy cùng lúc. Do vậy task pipeline có thể phát sinh **3 lượt model review cho mỗi milestone**, chưa tính arbiter và lượt sinh/retry. Đây là mức phơi nhiễm chi phí theo số milestone, không phải cost đo được; phải dùng usage thật để tính tiền/độ trễ.
- Ở cuối `decompose_and_validate`, critic violations làm ném `ProposalValidationGateError`. Tầng gate này không tạo self-correction prompt hoặc chạy sửa lại task sau khi critics review; lỗi được chuyển lên xử lý thất bại của proposal generation. Các retry cục bộ trước đó kiểm định task trong từng milestone không đồng nghĩa với retry sau kết quả critic cuối. Vì vậy critic task có khả năng **chặn/làm hỏng lượt tạo proposal**, nhưng chưa thể gọi là cơ chế tự cải thiện task ở nhánh đó. Tham chiếu: `backend/src/planning/application/services/milestone_scoped_decomposer.py:1777-1885,1895-1938`; `backend/src/planning/application/use_cases/proposal_generation_use_cases.py:1020-1055`.
- **Tier 3 judge:** kết quả là `pedagogical_score`, `judge_status` (`PASSED`/`NEEDS_REVIEW`/`REVIEW_PENDING`) và advisory warnings. Trong code được rà soát, judge không sửa payload; trạng thái `NEEDS_REVIEW` được trả như metadata của gate thay vì tự tạo một lần sửa. Đây là lớp đánh giá/gắn cờ, không phải tác nhân trực tiếp cải thiện task. Tham chiếu: `backend/src/planning/application/services/validation_gate/tier3_judge.py:315-343`; `backend/src/planning/application/services/milestone_scoped_decomposer.py:1924-1953`.

### 8.3. Gateway capability probe: kiểm tra vận hành, không phải quality gate

- Khi cold cache và gateway được cấu hình, probe thực hiện tối đa một lần gọi model-list và hai lần gọi model tối giản; cache chỉ nằm trong process. Model-list là kiểm tra khả dụng, hai generate-content probes có thể phát sinh usage. Tham chiếu: `backend/src/shared_kernel/infrastructure/external_ai/litellm_adapter.py:1440-1537`.
- Kết quả hiện được lưu vào `app.state.ai_gateway_probe` và ghi log mismatch. Rà soát source không tìm thấy consumer nào khác của `ai_gateway_probe`, nên không thấy probe tự chặn startup, đổi model, tắt schema-dependent path, hoặc sửa milestone/task. Vì vậy probe có thể hữu ích để quan sát mismatch khi có người/monitor đọc kết quả, nhưng **không trực tiếp làm output tốt hơn và chưa phải hard gate có tác dụng bảo vệ**. Tham chiếu: `backend/src/main.py:118-132`; tìm kiếm toàn `backend/src` và `frontend/src` chỉ thấy producer/state assignment, định nghĩa và log probe.

### 8.4. Mức kết luận sau bổ sung

| Câu hỏi | Kết luận source-level | Bằng chứng còn thiếu để quyết định sản phẩm |
|---|---|---|
| AI có cá nhân hóa không? | Có wiring; nhưng PENDING memory có thể vào prompt và mastery theo milestone UUID hạn chế chuyển giao liên roadmap. | Paired ablation với context/prompt capture và chấm mù. |
| AI có làm người học tiến bộ hơn không? | Không thể suy ra từ code. | Thử nghiệm người học có pre/post, retention trễ, adherence và cỡ mẫu phù hợp. |
| Critics làm milestone tốt hơn không? | Có thể kích hoạt self-correction; uplift chưa đo. | So sánh paired output, false positives, repair regression, cost và latency. |
| Critics làm task tốt hơn không? | Có thể chặn proposal; final critic path không tự sửa task. | Review-only replay và end-to-end ablation; ghi tỷ lệ fail/retry và outcome. |
| Tier 3 judge có cải thiện task không? | Source cho thấy chấm/gắn cờ, không sửa nội dung. | Chỉ giữ nếu cảnh báo được người dùng/hệ thống tiêu thụ và làm thay đổi quyết định có ích. |
| Gateway probe có giúp sinh milestone/task tốt hơn không? | Không; đây là probe khả năng gateway, không có đường tác động output. | Đo incident bị ngăn/chẩn đoán được so với số cold requests, latency và cost; xác định consumer/alert cụ thể. |

**Khuyến nghị:** giữ các deterministic Tier 1/2 và ràng buộc bảo mật/quota. Trước khi trả phí cho AI review, ưu tiên thử nghiệm tắt từng lớp bằng ablation sandbox; riêng task critics cần thiết kế sửa/retry có giới hạn hoặc đổi vai trò thành advisory trước khi đánh giá uplift. Với gateway probe, hoặc nối kết quả vào cảnh báo/hard gate có chủ đích, hoặc xác nhận nó chỉ là health telemetry và tính lại tần suất/chi phí. Không đổi feature flags chỉ từ source inspection.
