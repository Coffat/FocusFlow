# Đối soát bảng giá và ảnh hưởng báo cáo — 04/12/2026

**Đã sửa code định giá cho lượt ghi nhận mới; chưa thể tính lại đầy đủ dữ liệu lịch sử thiếu model/telemetry.** Người dùng đã chọn cho lưu model chưa có giá và đánh dấu UNPRICED ngày 04/12/2026. Không sửa dữ liệu DB hay số trong báo cáo gốc. Các giá bên dưới là ước tính, không phải hóa đơn CobHub.

Đã mở [bảng giá chính thức Google — Hydrogen Standard](https://aistudio.google.com/docs/pricing#gemini-4-hydrogen): input $1.50, cached input $0.075, output $7.50 mỗi 1M token; output đã gồm thinking. Đây là giá provider niêm yết, chưa xác minh cách gateway thu tiền. Chưa đối chiếu được ngày bắt đầu hiệu lực từ thông báo ra mắt; không tự bịa ngày đó.

Registry thuần domain hiện ở `shared_kernel/domain/model_pricing.py`; account service tái xuất helper để giữ tương thích. Hydrogen có lịch riêng, model/date không nhận diện gây UnknownModelPricingError ở lookup; luồng ghi nhận bắt và đánh dấu UNPRICED. Không gán model trống hoặc model gần giống Hydrogen vào Flash/Hydrogen. Ngày bắt đầu của lịch mới là ngày xác minh 04/12/2026; các ngày trước đó chưa đủ bằng chứng để tự áp giá mới. Giữ lịch LEGACY và 3.8 sẵn có, không cập nhật hàng DB lịch sử.

## Đối soát token có thật trong artifact

Nguồn: `docs/experiments/gate_ablation/runs.jsonl`, cộng đúng hai trường prompt_tokens/output_tokens theo arm. Có 162 bản ghi, 54 mỗi arm. Các dòng không có trường model/model_name/requested_model/resolved_model/model_id ở cấp cao nhất; chưa đủ để áp giá Hydrogen cho từng lần gọi.

| Arm | Số dòng | Prompt token ghi nhận | Output token ghi nhận | Tính lại với giả định giá cũ $0.75/$3.75 | Sau đính chính theo đúng model |
|---|---:|---:|---:|---:|---|
| ON | 54 | 2.771.575 | 420.099 | $3.6540525 | Chưa xác định, thiếu định danh model theo attempt |
| LLM_OFF | 54 | 928.228 | 378.361 | $2.11502475 | Chưa xác định |
| ALL_OFF | 54 | 930.785 | 389.869 | $2.1600975 | Chưa xác định |

Cột tính lại là phép tính trên token đã lưu với **giả định** giá cũ, không phải lời khẳng định mọi dòng thật sự dùng 3.8. Công thức `(prompt × 0.75 + output × 3.75) / 1_000_000`, không cộng thinking lần hai. Kết quả khác total_cost_usd trong analysis.json (ON 1.882; LLM_OFF 1.224; ALL_OFF 1.254): cần đối soát phạm vi từng call, token, cache và công thức trước khi sửa. Không có căn cứ gán chênh lệch này cho Hydrogen rồi nhân đôi mọi số.

Danh sách ảnh hưởng cần review: `docs/reports/def17-ai-cost-accounting-final-report.md`, `docs/experiments/gate_ablation/{runs.jsonl,analysis.json}`, các exp_13/exp_14 có danh sách gateway models. Sự xuất hiện Hydrogen trong danh sách model gateway **không chứng minh** experiment đã gọi Hydrogen. Chưa tìm được object JSON có một trong 5 trường định danh model trên mang Hydrogen trong lượt dò này; không diễn giải thành chứng minh không có call Hydrogen.

## Tỉ lệ tương đối

Một tỉ lệ chi phí chỉ bất biến khi toàn bộ chi phí hai nhóm cùng được nhân một hệ số. Khi nhóm có model/cache/usage chưa biết khác nhau, điều đó chưa được chứng minh. Vì vậy không xác nhận số −27,2% hoặc tỉ lệ trong các báo cáo trước là không ảnh hưởng. Giữ báo cáo gốc, thêm cảnh báo đối soát, chưa đưa các con số này thành kết luận tài chính.

## Chính sách đã triển khai

- Cho lưu model bất kỳ hợp lệ khi chưa có giá; API trả UNPRICED cho từng model chính/tier. Không chặn gọi LLM người học vì thiếu giá. Log warning và metadata cost_status=UNPRICED; số 0 trong cột estimated_cost_usd NOT NULL chỉ là placeholder, summary loại khỏi chi phí đã biết và báo INCOMPLETE_LOWER_BOUND/unpriced_attempts. Không trả cost/run như tổng đầy đủ khi thiếu giá hoặc telemetry.
- Dashboard admin cũng loại UNPRICED/UNKNOWN khỏi phần tiền đã biết; trả unpriced_calls, incomplete_cost_calls, cost_completeness_status và hiện cảnh báo tổng chưa đầy đủ. Không chỉ sửa helper summary trong khi màn hình vẫn cộng placeholder.
- Ba giá admin là tùy chọn, phải trống cả ba hoặc đủ input/cached/output, hữu hạn trong 0..1000000, tối đa 8 chữ số thập phân. Migration 0022 thêm NUMERIC(18,8) và CHECK; chưa chạy trên PostgreSQL thật.
- Giá admin được chụp cùng snapshot cấu hình và version qua provider → harness → quota recorder, ưu tiên registry chỉ khi model upstream có cùng canonical model. Model khác phải tra riêng, không áp giá model chính cho mọi tier. Phiên bản/rates được lưu trong metadata khi override thực sự áp dụng.
- Giá gateway luôn UNVERIFIED; chưa có hóa đơn đối soát. Cached-input rate có trong registry/calculator; chỉ dùng giảm giá khi có số cached token xác định. Luồng quota hiện chưa truyền số cached-input token riêng, nên ước tính prompt theo giá input đầy đủ; không tự suy ra lượng cache hoặc coi context cache là checkpoint miễn phí.
- Bootstrap cho phép LLM_API_KEY rỗng với AI_CONFIG_SOURCE=auto. Nhập khóa hợp lệ ở admin trước khi gọi gateway cần xác thực. Không đổi default Hydrogen/CobHub.

## Kiểm chứng sửa lỗi

Ba test tái hiện trước sửa đều thất bại: Hydrogen bị tính $4.50 thay vì $9 cho 1M input + 1M output; model lạ không có cost_status; summary không có unpriced_attempts. Sau sửa đã qua. Đây là vector unit test, **không phải một lượt gọi hay khoản tiền thực trả**. Bộ hồi quy bao gồm cached input/thinking không cộng hai lần, ngày chưa được xác minh, alias gần giống, override theo canonical/version, lưu model lạ không giá, và không gán placeholder thành miễn phí. Hai kỳ vọng test cũ áp giá Flash cho Hydrogen đã được đối soát và sửa theo nguồn chính thức, không xóa test.

Còn thiếu: migration round-trip trên PostgreSQL, đối soát hóa đơn gateway và phục hồi dữ liệu model/telemetry đủ tin cậy để tính lại các thí nghiệm trên. Không suy diễn tỉ lệ chi phí từ dữ liệu thiếu.
