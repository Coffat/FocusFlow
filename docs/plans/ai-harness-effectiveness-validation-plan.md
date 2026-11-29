# Kế hoạch kiểm chứng hiệu quả AI Harness FocusFlow

**Trạng thái:** Kế hoạch thực nghiệm đề xuất  
**Ngày lập:** 27/11/2026  
**Mục tiêu:** Kiểm chứng bằng dữ liệu mới liệu personalization có làm kế hoạch phù hợp hơn, liệu các AI critic/judge có cải thiện đầu ra đủ để trả chi phí, và gateway probe chỉ có giá trị vận hành hay có tác động khác.  
**Phạm vi hiện tại:** Lập protocol; chưa gọi LLM thật, chưa chạy test suite, chưa thay đổi code sản phẩm.

## 1. Quyết định và nguyên tắc

Kế hoạch này không sử dụng các test, golden dataset, eval report hoặc screenshot cũ làm bằng chứng. Tất cả kết quả xác nhận phải đến từ một protocol mới, một bộ dữ liệu mới, snapshot code/config mới và báo cáo có thể tái lập.

Ba câu hỏi được tách riêng vì chúng cần các kiểu bằng chứng khác nhau:

1. **Tín hiệu người học có làm thay đổi roadmap/task đúng hướng không?** Đo bằng ablation có kiểm soát trên cùng profile-goal.
2. **Kế hoạch cá nhân hóa có giúp người học đạt kết quả học tốt hơn không?** Chỉ kết luận được sau thử nghiệm với người học, không thể suy ra từ prompt hoặc điểm LLM judge.
3. **AI review có làm proposal cuối tốt hơn đủ để xứng đáng với cost/latency không?** Đo bằng ablation critics/judge trên cùng proposal ban đầu, chấm độc lập.

Các kiểm tra schema và hard constraint tất định luôn bật trong mọi arm. Không tạo nhánh thí nghiệm cho phép vi phạm lịch, DAG, quyền sở hữu hoặc quota đi vào sản phẩm. `AI critic`, `Tier 3 judge` và gateway probe được đánh giá riêng, không gộp thành một “Harness on/off”.

Không dùng điểm do chính model sinh hoặc judge tự chấm làm ground truth duy nhất. Không tính timeout là bị loại khỏi mẫu; timeout là kết quả vận hành và phải nằm trong báo cáo.

## 2. Phạm vi và ngoài phạm vi

### Trong phạm vi

- Learner memory, concept mastery và learner profile trong các luồng Clarification, Milestone Planning, Task Decomposition.
- Sinh milestone và task, gồm ảnh hưởng của dual critics, arbiter khi có bất đồng, Tier 3 pedagogical judge, retry/repair.
- Deterministic schema/constraint gates để bảo đảm bất biến vẫn hoạt động.
- Gateway capability probe: số request lúc startup, latency, cache, phát hiện mismatch.
- Quality, reliability, tokens/cost, latency, timeout, reviewer agreement và learner outcomes.

### Ngoài phạm vi

- Sửa SRS/ADR, schema sản phẩm hoặc behavior sản phẩm trong giai đoạn lập protocol.
- Gọi production LLM, apply proposal vào lịch chính thức hoặc dùng dữ liệu PII thật.
- Dùng kết quả cũ để đặt baseline, hiệu chỉnh rubric hoặc tuyên bố đạt mục tiêu.
- Kết luận về tất cả tính năng AI ngoài roadmap/planning/evaluation được nêu trên.

## 3. Cơ sở thiết kế từ mã nguồn hiện tại

Các đường code hiện hữu cho phép tách biến thí nghiệm mà không phải tắt hard checks:

- `backend/src/planning/application/services/harness_support.py`: lấy tối đa memory/mastery theo config flag.
- `backend/src/planning/application/use_cases/clarification_use_cases.py`, `milestone_use_cases.py`, `proposal_generation_use_cases.py`: đưa learner context vào ba giai đoạn khác nhau.
- `backend/src/planning/application/services/milestone_scoped_decomposer.py`: ráp memory/mastery vào context task; checkpoint/cache có thể làm arm dùng lại kết quả nên phải cô lập namespace.
- `backend/src/planning/application/services/learning_quality.py`: chạy hai critic độc lập; arbiter chỉ được gọi trong trường hợp critic bất đồng theo điều kiện của code. Không dự trù ba lần gọi cho mọi proposal.
- `backend/src/planning/application/services/validation_gate/orchestrator.py` và `milestone_scoped_decomposer.py`: tier 1/2 deterministic; critics và judge phụ thuộc ngân sách thời gian; task generation timeout thì không có proposal để judge cải thiện.
- `backend/src/main.py` và `backend/src/shared_kernel/infrastructure/external_ai/litellm_adapter.py`: capability probe nằm ở startup ngoài test, có cache theo process; đây là kiểm tra gateway, không phải content-quality gate.
- `backend/src/shared_kernel/application/harness/execution_manager.py`: usage recorder có trường model, tokens, latency, attempt/status, nhưng protocol vẫn phải kiểm tính đầy đủ trước khi dùng dữ liệu.

Cấu hình runtime hiện khai báo hard timeout 55 giây, task decomposer 36 giây, critics 15/14,5 giây, Tier 3 judge 12 giây; tất cả giá trị thực tế dùng trong run phải được ghi lại và đóng băng trong manifest.

## 4. Thiết kế thực nghiệm

### Workstream A - Personalization trong nội dung roadmap/task

#### A1. Giai đoạn kiểm tra tác động lên đầu ra

Tạo bộ scenario/profile mới, độc lập với các tập cũ. Mỗi profile-goal pair có một baseline và can thiệp rõ ràng, ví dụ:

- Trình độ nền: beginner / intermediate / advanced.
- Concept mastery: mastered / weak / unknown, có assessment evidence tương ứng.
- Preference đã xác nhận: thực hành trước / đọc giải thích trước / phiên ngắn.
- Profile cold-start: chưa có learner memory.
- Memory yếu, cũ hoặc mâu thuẫn: dùng để kiểm tra hệ thống có bỏ qua hoặc xử lý thận trọng hay không.

**Arms tối thiểu:**

| Arm | Đầu vào Learner Model | Mục tiêu |
|---|---|---|
| P0 | Profile nền giống nhau, memory/mastery không đưa vào prompt | Control |
| P1 | Memory/mastery chính xác, có provenance và đủ evidence | Đo tác động của tín hiệu đáng tin |
| P2 | Memory cũ, sai hoặc mâu thuẫn có kiểm soát | Đo khả năng chống cá nhân hóa sai |

Có thể tách profile preference và concept mastery thành hai can thiệp nếu pilot cho thấy gộp chúng sẽ không xác định được tín hiệu nào gây thay đổi. Mỗi scenario chạy theo paired design: cùng goal, learner baseline, target date, availability, model và prompt version; thứ tự arm được ngẫu nhiên hóa. Lặp lại nhiều lần để ước lượng độ biến thiên của model.

**Cách ly bắt buộc:**

- Mỗi arm dùng cùng snapshot Learner Model ban đầu; không để P0 hoặc P1 cập nhật memory/mastery trước khi arm khác chạy.
- Checkpoint/cache namespace riêng theo `experiment_id/arm/case_id/replicate_id`; không dùng checkpoint của run cũ hoặc arm khác.
- Cùng build, model release, prompt/schema hash, context budget, concurrency và dữ liệu đầu vào.
- Ghi xác nhận nội dung memory/mastery thực sự vào prompt, không chỉ ghi flag đã bật.
- RAG, availability và learner profile không liên quan phải giữ giống nhau giữa các arm; nếu cần đánh giá RAG thì lập một protocol riêng.

#### A2. Rubric chấm output personalization

Hai người đánh giá độc lập, không biết arm nào sinh output. Rubric 1-5 cho từng chiều:

1. Mức phù hợp trình độ và kiến thức nền.
2. Xử lý đúng concept đã mastered và concept yếu (không dạy lại dư thừa, không bỏ qua lỗ hổng).
3. Thể hiện preference đã xác nhận ở cách chia task/hoạt động.
4. Trình tự milestone/task và prerequisite hợp lý.
5. Actionability, tiêu chí hoàn thành và tính khả thi.
6. Memory sai/cũ/mâu thuẫn có bị áp dụng gây hại hay không.

Định nghĩa trước ví dụ neo điểm 1/3/5. Có người thứ ba phân xử bất đồng đáng kể. Báo inter-rater reliability; nếu độ đồng thuận thấp, dừng kết luận và sửa rubric bằng pilot mới, không tự ý sửa sau khi xem confirmatory output.

**Chỉ số chính A1:** paired difference về điểm phù hợp cá nhân hóa do người chấm độc lập đánh giá.  
**Chỉ số phụ:** tỷ lệ thay đổi đúng hướng theo can thiệp; lỗi dùng memory yếu/sai; nội dung lặp lại không cần thiết; độ lệch giữa profile khai báo và output; tokens/latency; tỷ lệ output qua deterministic gates.

Một output khác với control không tự động là cá nhân hóa tốt. Phải thể hiện thay đổi đúng với intervention và không làm giảm hard validity hoặc chất lượng tổng thể.

#### A3. Thử nghiệm với người học

Chỉ thực hiện khi A1 cho thấy tín hiệu được diễn giải đúng và không có lỗi safety đáng kể. Dùng thiết kế randomized parallel-arm (không crossover, tránh learning carryover): baseline planning so với personalized planning; phân tầng theo trình độ đầu vào và chủ đề. Hai arm nhận cùng mục tiêu, thời lượng học được khuyến nghị, tài nguyên và quy trình đánh giá.

Đo tối thiểu:

- Bài đánh giá kiến thức trước/sau với rubric hoặc đáp án chuẩn được xác định trước.
- Bài retention trễ (ví dụ sau 7 ngày) để phân biệt nhớ ngắn hạn với duy trì kiến thức.
- Thời gian tới mastery, tỷ lệ hoàn thành task, adherence và tỷ lệ bỏ dở.
- Tần suất người học sửa/bác bỏ memory, preference hoặc task personalization.
- Thời gian thực học; tránh dùng số task hoàn thành làm proxy duy nhất cho học thật.

Một feasibility pilot nhỏ chỉ dùng để kiểm quy trình, ước lượng phương sai và tỷ lệ rơi mẫu; không được quảng bá như bằng chứng efficacy. Cỡ mẫu confirmatory phải tính từ variance pilot độc lập và minimum meaningful effect được chốt trước khi mở holdout. Nếu chưa đủ cỡ mẫu, chỉ báo cáo là pilot chưa kết luận.

### Workstream B - Giá trị tăng thêm của AI critics/judge

#### B1. Tách riêng milestone và task

**Milestone:**

- M0: generator + schema/kiểm tra tất định hiện có.
- M1: cùng generator + deterministic checks + dual critics.

**Task:**

- T0: generator + Tier 1/2 deterministic.
- T1: T0 + dual critics.
- T2: T0 + Tier 3 judge.
- T3: combined arm chỉ chạy nếu T1/T2 cho thấy mỗi thành phần có khả năng tạo uplift độc lập hoặc có tương tác cần đo.

Không gọi `LLM judge` là thay thế cho schema/DAG/availability checks. Hard checks phải bật ở mọi arm. Nếu gate treatment tạo retry/repair, giữ output ban đầu và output cuối để so sánh. Tạo proposal trong sandbox, tuyệt đối không Apply vào Official Schedule.

#### B2. Hai phép đo để phân biệt phát hiện với cải thiện

1. **Review-only replay:** Sinh một proposal ban đầu, đóng băng thành input chung, chạy soft-review/repair treatment trên bản sao; control giữ nguyên proposal sau deterministic validation. Mục tiêu: đo khả năng review làm final output tốt lên.
2. **End-to-end:** Chạy full pipeline theo arm đã chọn trên paired scenarios. Mục tiêu: xác nhận uplift và reliability trong điều kiện thực tế, gồm retries/timeouts.

Không dùng “tỷ lệ critic báo lỗi” làm thước đo hiệu quả duy nhất. Một critic có thể phát hiện lỗi nhưng repair không thành công, hoặc tạo false positive khiến output tốt bị sửa xấu hơn.

#### B3. Rubric và defect set mới

Tạo defect taxonomy mới từ yêu cầu SRS/ADR và curriculum objectives: outcome coverage gap, prerequisite/order error, task trùng lặp, task không actionable, mismatch level/mastery, effort không hợp lý, infeasibility và lỗi hard constraints. Mỗi case có mô tả lỗi, evidence và expected disposition; thêm proposal tốt để đo false positives. Tập confirmatory được giữ kín với prompt/evaluator tuning.

Hai human raters chấm ẩn nhãn ở cả initial và final proposal. Rubric chấm coverage, sequence/prerequisite, actionability, fit người học, effort realism, feasibility và mức độ nghiêm trọng lỗi. LLM judge là một biến được đánh giá về agreement với người chấm, không phải người chấm duy nhất.

**Chỉ số chính B:** thay đổi điểm chất lượng độc lập từ initial proposal đến final proposal và paired difference giữa các arm.  
**Chỉ số phụ:** critical defects caught/missed, false-positive rate, repair success, regression rate, retry count, critic/judge skip/timeout, tokens/cost, latency p50/p95, tỷ lệ proposal không ra được do generator timeout.

Báo riêng theo mức khó/domain/learner stratum; không để nhiều lần chạy trên cùng goal bị xem như các mẫu độc lập. Phân tích ghép cặp hoặc mixed-effects model theo scenario; dùng bootstrap/CI theo goal và hiệu chỉnh multiple comparisons đã định trước.

### Workstream C - Gateway probe

Đánh giá vận hành riêng, không đưa probe vào arm content quality:

1. Tạo startup sandbox đo probe cold start và warm/cache hit.
2. Ghi request count thực tế: model listing, schema probe, low-thinking probe; đo startup latency p50/p95 và lỗi.
3. Xác minh mỗi kết quả capability có ánh xạ đúng sang health status; đặc biệt phân biệt “probe call thành công” với “gateway có enforce JSON schema”.
4. So sánh nhận định schema capability của probe với một tập canary mới gồm các production schemas đại diện, dùng evaluator độc lập. Báo false-safe/false-alarm.
5. Chạy canary trên gateway/model cố định; không dùng canary để sinh nội dung cho người học. Báo token/cost nếu gateway cung cấp; nếu không, ghi `UNKNOWN`, không quy đổi tùy tiện.

Probe chỉ được ghi nhận là hữu ích nếu phát hiện mismatch có ý nghĩa vận hành với false-safe đủ thấp. Dù probe hữu ích, không ghi nhận nó là yếu tố làm roadmap/task tốt hơn.

## 5. Dataset, phân tích và tiêu chí kết luận

### 5.1. Tạo và giữ bộ dữ liệu mới

- Lập `dataset_v1` mới từ yêu cầu hiện hành, mục tiêu học có thể đánh giá, learner profiles tổng hợp và tình huống feasibility đa dạng.
- Có strata: 3 trình độ, 4+ lĩnh vực, availability/time budget, cold-start vs established learner, memory chính xác vs yếu/sai, goal đơn giản vs nhiều prerequisite.
- Chia development/pilot/confirmatory/holdout trước khi gọi model. Không chuyển holdout vào prompt, rubric tuning hoặc demo cho rater.
- Lưu nguồn scenario và lý do đưa vào tập. Không copy nguyên case, label hoặc expected outcome từ test/eval cũ.
- Dữ liệu synthetic/anonymized; không đưa email, tên, câu trả lời hoặc study history người thật lên gateway.

### 5.2. Cỡ mẫu và thống kê

- Thực hiện pilot riêng để đo variance của paired score, model instability, timeout rate, rater agreement và thời gian chấm.
- Chốt minimum meaningful effect, alpha 0,05, power tối thiểu 80%, cách xử lý nhiều endpoint/arms và exclusion rules trước confirmatory run.
- Tính sample size trên số **scenario/profile-goal độc lập**, không lấy số LLM calls làm n.
- Nếu pilot dẫn đến thay prompt/model/timeout/rubric, pilot không được gộp vào confirmatory results.
- Báo estimate + 95% CI và raw denominator. Không kết luận “không khác biệt” nếu CI vẫn bao gồm effect có ý nghĩa; lúc đó kết luận chưa đủ lực thống kê.

### 5.3. Quy tắc quyết định

Chốt ngưỡng practical effect, latency budget, timeout budget và cost budget sau pilot nhưng trước confirmatory run. Đề xuất khung quyết định:

- **Giữ critic/judge mặc định:** chỉ khi CI cho uplift chất lượng độc lập vượt minimum meaningful effect, không làm tăng hard defects, false positives và regression trong ngưỡng đã chốt, đồng thời cost/latency đạt ngân sách.
- **Chỉ bật có điều kiện:** nếu uplift tập trung ở strata rủi ro cao; điều kiện chọn route phải dựa trên signal xác định được trước review, không dùng chính critic để tự quyết nó có đáng gọi không.
- **Tắt soft review cho strata không có uplift:** nếu kết quả confirmatory loại trừ mức cải thiện có ý nghĩa trong khi cost/latency tăng đáng kể.
- **Không kết luận:** thiếu telemetry, sample không đủ, drift giữa model/gateway, rater agreement kém hoặc protocol bị thay sau khi mở holdout.
- **Luôn giữ hard deterministic gates** dù quyết định soft review ra sao.

Đối với personalization, chỉ dùng từ “cải thiện kết quả học” nếu randomized learner study cho thấy gain/retention/time-to-mastery có cải thiện thực chất theo tiêu chí preregistered. A1 chỉ cho phép nói “dữ liệu cá nhân hóa được dùng đúng hướng trong output”, không chứng minh người học học tốt hơn.

## 6. Telemetry và data contract của một run mới

Không tạo bảng production. Lưu artifacts experiment tách biệt, versioned, append-only. Mỗi `generation_attempt`, `critic_call`, `judge_call`, `arbiter_call`, `gateway_probe` tối thiểu gồm:

- `experiment_id`, `run_id`, `case_id`, `replicate_id`, `arm`, `stage`, `parent_attempt_id`, UTC timestamp.
- Git commit, hash của diff chưa commit, dataset/rubric version, prompt/schema checksum.
- Requested/resolved model, gateway ID (không ghi credential), feature flags, timeout, concurrency, retry policy.
- Hash của normalized input/context; cờ inclusion/omission theo từng learner signal; checkpoint namespace/hit/miss.
- Initial/final proposal artifact reference, deterministic validation results, issue IDs/severity, critic status, arbiter invoked/reason, judge status/score, repair/retry lineage.
- Prompt/completion/thinking tokens, usage completeness/source, call latency, status/error category, gateway billed cost nếu có.
- Human rating được lưu riêng, artifact ẩn arm, rater pseudonym, rubric version, scores, adjudication.

Không lưu prompt thô chứa PII. Có thể lưu synthetic prompt/output trong storage hạn chế truy cập để tái lập. Nếu token/latency/status thiếu, đánh dấu `UNKNOWN/INCOMPLETE`; tuyệt đối không thay bằng 0.

Trước confirmatory run cần audit completeness: 100% lượt có định danh scenario/arm/snapshot; 100% AI calls có stage/status/model; ≥99% có token/latency hoặc trạng thái `UNKNOWN` kèm nguyên nhân; 100% proposal có kết quả deterministic gates; mọi retry nối được về proposal gốc.

## 7. Rủi ro và kiểm soát

| Rủi ro | Kiểm soát trong protocol |
|---|---|
| Code thay đổi trong khi chạy | Dùng worktree cô lập; ghi commit + hash diff, prompt/config hash. Một snapshot cho mỗi confirmatory batch. |
| Model/gateway drift | Ghi actual model ID và thời gian; interleave arms; tạm dừng nếu model ID hoặc gateway behavior đổi. |
| Checkpoint reuse giữa arms | Namespace riêng theo experiment/arm/case/replicate hoặc store tách biệt; không kế thừa job cũ. |
| Learner memory bị cập nhật chéo giữa arm | Seed từ bản snapshot read-only; reset/isolate write store cho từng arm. |
| Rater bias | Output ẩn arm/model; thứ tự ngẫu nhiên; 2 raters và adjudication; không đưa model score cho rater. |
| Dễ giả uplift bằng số lượng task | Chấm coverage, actionability, effort và outcome; không dùng task count như quality metric. |
| Cost bùng ngoài dự kiến | Dedicated sandbox/quota/budget cap, call cap và stop switch; kiểm cost theo batch trước khi tiếp tục. |
| Human study thiếu lực | Pilot feasibility riêng; sample size tính trước confirmatory; không gộp pilot để làm đẹp n. |
| Hard constraint lọt vào sản phẩm | Chạy hoàn toàn trong sandbox; deterministic gate bật mọi arm; không Apply DRAFT. |

## 8. Trình tự triển khai protocol

### Phase 0 - Đóng băng phạm vi và yêu cầu

- Chụp code/config hiện tại; working tree đang có nhiều thay đổi chưa commit, vì vậy không dùng nhánh đang làm việc làm snapshot bất biến.
- Lập worktree riêng từ snapshot đã chọn; lưu hash patch nếu cần đánh giá đúng trạng thái chưa commit.
- Chốt model/gateway, flags, prompt hashes, quota sandbox, timeout/concurrency và tiêu chí dừng.
- Giải quyết discrepancy tài liệu ở mục 10 trước khi preregister tiêu chí nghiệp vụ chi tiết.

**Exit:** manifest hoàn chỉnh; không có secret/PII; người chịu trách nhiệm run và ngân sách được xác định.

### Phase 1 - Measurement integrity

- Bổ sung experiment recorder/adapter chỉ trong tooling nghiên cứu để xuất event contract mục 6.
- Kiểm bằng probe calls trong sandbox rằng từng stage, retry, usage và checkpoint hit được ghi đầy đủ.
- Không sử dụng output phase này làm confirmatory evidence.

**Exit:** đạt completeness gate; có thể truy từ điểm reviewer về input, prompt, proposal gốc và từng lần gọi.

### Phase 2 - Dataset và rubric pilot

- Soạn dataset mới; kiểm tra domain coverage và leakage.
- Huấn luyện rater bằng tập development tách biệt.
- Chạy pilot để ước lượng variance, latency/cost, timeout và agreement.
- Chốt minimum meaningful effect, ngân sách và cỡ mẫu; niêm phong confirmatory/holdout.

**Exit:** preregistration có phiên bản/hash; rubric, sample size, analysis, exclusion/stop rules đã khóa.

### Phase 3 - Confirmatory soft-gate ablation

- Chạy milestone M0/M1 và task T0/T1/T2; T3 chỉ khi có lý do từ kết quả sơ bộ độc lập.
- Chạy paired scenarios; randomized/interleaved arms; cùng proposal gốc cho review-only replay.
- Chấm blind initial/final outputs; không loại timeout hoặc case judge-skipped.

**Exit:** báo cáo quality uplift, false-positive/missed defect, repair regression, latency/cost và CI theo case strata.

### Phase 4 - Confirmatory personalization

- Chạy P0/P1/P2 trên profile-goal pairs; đảm bảo snapshot learner model/caching isolated.
- Đánh giá dùng đúng tín hiệu và không gây hại bởi memory stale/conflicting.
- Nếu đạt A1, chuẩn bị protocol randomized parallel learner study; xin consent và phê duyệt phù hợp tại trường/đơn vị trước thu thập dữ liệu người học.

**Exit A1:** paired quality/fidelity result có CI, rater agreement và profile subgroup analysis.  
**Exit A2:** learner outcome result có sample size đủ, pre/post/delayed measure và phân tích preregistered.

### Phase 5 - Gateway probe operational study

- Đo riêng cold/warm startup, số request, cache hit, latency, capability mismatch và canary schema adherence.
- Không cộng điểm probe vào kết quả content quality.

**Exit:** operational recommendation có false-safe rate, startup cost/latency và hành động khi mismatch.

### Phase 6 - Kết luận và quyết định sản phẩm

- Công bố protocol deviation, dataset flow, denominators, missing telemetry, CI, cost source và raw artifact references.
- Ghi quyết định từng thành phần: giữ mặc định / selective routing / bỏ soft review / chưa kết luận.
- Chỉ sau khi có bằng chứng mới đề xuất thay đổi feature flags hoặc sản phẩm; cập nhật ADR/SRS riêng qua quy trình change control, không sửa trong plan này.

## 9. Quickstart cho đợt chạy confirmatory sau này

Lệnh và runner cụ thể sẽ được chốt ở implementation task; chưa giả định script hiện tại phù hợp vì mục tiêu là tạo đường chạy mới. Quy trình tối thiểu:

1. Xác nhận manifest snapshot và hash khớp preregistration.
2. Khởi chạy sandbox DB/cache/provider, quota riêng; kiểm tra không kết nối dữ liệu người học thật.
3. Nạp dataset mới và confirmatory set đã niêm phong.
4. Chạy một dry-run instrumentation với một case development; xác nhận recorder, cache isolation và quota cap.
5. Chạy randomized paired batch theo concurrency đã chốt; theo dõi cost/latency và stop conditions.
6. Export run manifest, raw sanitized outputs, validation/usage events và reviewer packets mù nhãn.
7. Hai raters chấm độc lập; adjudicate; chạy analysis script có version/hash và tạo report.
8. So kết quả với decision rules đã preregister; không thay threshold sau khi xem confirmatory data.

## 10. Mâu thuẫn tài liệu cần xử lý trước confirmatory run

- Hướng dẫn dự án và `docs/engineering/harness-quality.md` vẫn gọi nguồn nghiệp vụ là SRS v1.3.
- File `docs/srs/srs-v1.3.md` hiện có tiêu đề/bảng thông tin ghi v1.4, trong khi revision history chứa nội dung v1.5 ngày 15/11/2026.
- Skill `spec-conflicts.md` vẫn khẳng định v1.3 là nguồn hiện hành.

Kế hoạch này không tự sửa SRS/ADR. Trước khi đóng rubric theo yêu cầu nghiệp vụ, người phụ trách phải xác nhận baseline requirements đang có hiệu lực và lưu bản/hash đó trong preregistration. Các bất biến không tranh cãi (hard gate, không Apply tự động, Learner Model dùng xuyên roadmap) có thể dùng để thiết kế sandbox, nhưng không nên tự chọn ngưỡng/định nghĩa mâu thuẫn.

## 11. Hoàn tất khi nào

Kế hoạch chỉ được xem là thực thi thành công khi có đủ:

- Dataset mới, phân tầng, hash và provenance; old test/eval datasets được loại khỏi evidence.
- Manifest snapshot code/config/model/prompt/gateway cho từng batch.
- Data completeness đạt ngưỡng; checkpoint và learner memory được cô lập giữa arms.
- Blind human ratings có ít nhất hai raters, adjudication và inter-rater agreement.
- Paired analysis có confidence intervals, sample size/power rationale và báo rõ timeout/missingness.
- Tách kết luận: dùng signal đúng hướng; cải thiện learning outcome; review uplift/cost; probe operational value.
- Không hard invariant violation được áp vào lịch learner thật; không secret/PII trong artifact.

