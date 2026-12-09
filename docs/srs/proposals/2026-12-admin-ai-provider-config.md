# Đề xuất UC-ADMIN-AI-CONFIG — Cấu hình LLM

Trạng thái: triển khai thử trong working tree theo plan 04/12/2026; chưa nghiệm thu staging hoặc PostgreSQL thật. Bảng ai_provider_configs đã được người dùng duyệt ngày 04/12/2026: **36 → 37 bảng, shared_kernel 4 → 5**. Không sửa SRS/ADR/AGENTS gốc. Khi mở PR WP6 cần đưa câu duyệt này vào mô tả.

Actor: ADMIN, được kiểm tại dependency RBAC và use case ghi. Learner không có quyền đọc/test/lưu lịch sử. Mục tiêu: thay provider, URL, key và model cho workflow mới mà không restart. Mặc định vẫn Hydrogen qua CobHub, không seed bảng.

Acceptance criteria:

1. Bảng rỗng → env fallback; AI_CONFIG_SOURCE=env hoặc LLM_PROVIDER=mock/local_mock → bỏ qua DB trong runtime. Offline CI không bị cấu hình DB đổi provider.
2. GET chỉ trả last4, không trả plaintext hoặc ciphertext. Key không nằm trong repr/request log; trường api_key và api_key_encrypted bị redact.
3. PUT ghi lịch sử append, bản cũ inactive; advisory transaction lock bảo vệ cả lần lưu đầu; unique partial index giữ tối đa một active; version lệch trả 409. Blank key giữ key DB (hoặc env ở lần lưu đầu). Clear key chỉ hợp lệ với gateway không bắt buộc xác thực, provider trực tiếp vẫn yêu cầu key.
4. Encryption dùng Fernet và FERNET_KEY. Repository không commit, use case qua AsyncUnitOfWork. updated_by_user_id không FK sang account; không thêm JOIN liên context.
5. Cache runtime TTL ≤15 giây và Redis version invalidation. Cấu hình được chụp khi tạo LLM provider cho mỗi workflow; adapter dùng snapshot suốt workflow, kể cả nhiều lượt gọi/stream. Snapshot được ghi log provider/model/version, không key. Đây là điểm resolve ở composition root trước khi gọi adapter, không mutate adapter dùng chung giữa các request.
6. HTTPS và kiểm IP/DNS endpoint khi admin lưu/test ở production; không metadata/link-local/private. HTTP chỉ cho localhost/127.0.0.1/host.docker.internal ngoài production. Direct Gemini phân biệt bằng thinking_control=param và base_url trống; CobHub model_suffix vẫn yêu cầu URL.
7. POST test dùng **form chưa lưu**, timeout 15 giây, 5 lần/phút/admin (Redis fail-closed), đi qua AIExecutionManager và prompt registry admin-ai-connection-probe@1.0.0. Đây là hoạt động hệ thống: không trừ quota người học, ghi structured log thay ai_usage_logs có ràng buộc người học. Không trả lỗi SDK nguyên văn.
8. UI tiếng Việt; key password trống và mask last4; form sửa thì kết quả test hết hiệu lực; không dùng kết quả test đang bay cho form đã thay đổi; chưa test thì ConfirmDialog trước lưu; 409 yêu cầu tải lại. Kiểu lấy từ schema.d.ts; withCredentials; subscriptions dọn khi destroy.

## TODO(spec): giá model và kiểm chứng còn thiếu

Người dùng đã chốt ngày 04/12/2026: **cho lưu model chưa có giá và đánh dấu UNPRICED**. Registry không fallback model lạ về Flash. Hydrogen Standard $1.50/$0.075/$7.50 từ Google, bắt đầu bản xác minh 04/12/2026, chưa khẳng định ngày ra mắt. Không sửa lịch sử DB.

Migration 0022 bổ sung ba cột NUMERIC(18,8) nullable; CHECK cả ba trống hoặc đủ ba giá trong khoảng 0..1000000. Giá admin ưu tiên registry chỉ cho đúng canonical model, được chụp theo version cùng workflow. Model tier hoặc upstream khác phải tra riêng. Không có giá vẫn log token, warning và cost_status=UNPRICED; số 0 trong estimated_cost_usd là placeholder NOT NULL, loại khỏi tổng đầy đủ. Summary có unpriced_attempts, INCOMPLETE_LOWER_BOUND và không trả cost/run khi chưa đủ dữ liệu. Cache checkpoint vẫn là chi phí 0 đã biết.

UI có giá tùy chọn, bảng giá từng model đã lưu và nguồn. Bootstrap cho phép key rỗng với AI_CONFIG_SOURCE=auto; nhập key qua admin trước khi gọi dịch vụ yêu cầu xác thực. Chưa nghiệm thu DB/worker/browser thật.

Dashboard vận hành trả thêm unpriced_calls, incomplete_cost_calls và cost_completeness_status. SQL aggregate loại tiền UNPRICED/UNKNOWN khỏi tổng đã biết, vẫn giữ số call/token; UI ghi rõ tổng chưa đầy đủ và số lượt thiếu giá/telemetry. Test PostgreSQL tách schema kiểm thêm tổng có cả priced, unpriced, unknown, cached và partial; chưa chạy thành công trên máy này.
