# Cấu hình payment sandbox FocusFlow

Ngày kiểm tra: 29/11/2026, giờ Việt Nam. Workspace: `/Users/vuthang/Documents/FocusFlow`.

## Cấu hình đã đặt

| Hạng mục | Giá trị / trạng thái |
| --- | --- |
| Compose riêng | `docker-compose.payment-sandbox.yml`, project `focusflow-payment-sandbox` |
| Credentials riêng | `outputs/payment-sandbox.env.local`, quyền `0600`, được Git bỏ qua |
| VNPay | Đã có TMN code/hash secret; endpoint cố định `https://sandbox.vnpayment.vn/paymentv2/vpcpay.html` |
| MoMo / PayOS | Tắt trong danh sách phương thức; không sử dụng keys production |
| AI / Calendar | `LLM_PROVIDER=mock`, `CALENDAR_PROVIDER=local_mock`; không truyền API keys AI |
| UI checkout | Mặc định `FREE_BETA`; chỉ bật khi chủ động chạy UAT |
| CLI checkout | `FF_SANDBOX_ENABLE=0`, chưa gọi provider |
| Frontend / browser return | `http://localhost:53000` |
| API local | `http://127.0.0.1:58000` |
| Callback ingress local | `http://127.0.0.1:58080`, script chưa được khởi động |
| Database | `focusflow_payment_test`, port `55432`, volume riêng |
| Redis / Mailpit | Port `56379` / `58025`, tách stack đang có |
| Public API origin | Còn thiếu; chưa mở tunnel |

Tất cả port của stack sandbox chỉ bind `127.0.0.1`. Compose này là cấu hình độc lập, không ghép override vào stack hiện tại.

Trong code, `ENVIRONMENT=test` không chuyển endpoint payment sang sandbox. Vì thế bộ cấu hình riêng cố định endpoint, không dùng các biến credentials payment chung. Runner không tự đọc `.env`, không source shell; chỉ đọc các biến `FF_SANDBOX_*` được cho phép từ file truyền rõ. Không dùng `docker compose config` không có `--quiet` khi chia sẻ log vì có thể lộ khóa.

Frontend local là đích browser return, không phải server-to-server IPN. Đây là cấu hình phục vụ người kiểm thử trên chính máy này; chưa xác minh VNPay chấp nhận return URL local cho merchant cụ thể. Nếu provider yêu cầu HTTPS frontend, cần cấu hình origin HTTPS riêng; proxy callback bên dưới không cung cấp frontend hay API đọc giao dịch.

## Callback giới hạn cho tunnel

`scripts/payment_callback_proxy.py` chỉ cung cấp:

- `GET /`: thông báo FocusFlow sandbox để dùng làm website giới thiệu khi đăng ký merchant.
- `GET /api/v1/account/billing/webhooks/vnpay`: chuyển nguyên query bytes tới API sandbox local port `58000`, để backend kiểm chữ ký và settlement như hiện tại.

Các đường auth, admin, checkout, mock-confirm, tài liệu API và callback provider khác bị chặn. Proxy không chuyển tiếp cookie/Authorization của caller, không trả cookie/redirect upstream, không dùng proxy từ environment và không bật access log chứa chữ ký IPN. Không tunnel trực tiếp port `58000`, `55432`, `56379` hoặc stack chính.

Backend sandbox dùng riêng `backend/supervisord.payment-sandbox.conf` với `--no-access-log`, không dùng `--reload`. Cấu hình này tránh ghi query có chữ ký VNPay vào log Uvicorn ở chặng proxy → backend. Compose mount file này chỉ đọc; cấu hình Supervisord của stack chính giữ nguyên.

## Cách chạy sau khi có quyền truy cập Docker

Chạy từ gốc repo:

```bash
docker compose --env-file outputs/payment-sandbox.env.local -f docker-compose.payment-sandbox.yml config --quiet
docker compose --env-file outputs/payment-sandbox.env.local -f docker-compose.payment-sandbox.yml up --build -d
```

Backend entrypoint chạy Alembic trên DB riêng trước khi chạy API/worker/scheduler. Dùng `development` để worker thực sự dùng Redis Streams; `test` trong code chọn `InMemoryBroker`, không phù hợp cho stack nhiều process này. Database và gateway vẫn được cô lập bởi cấu hình riêng.

Kiểm tra `http://localhost:58000/api/health` trước khi nối callback. UI test ở `http://localhost:53000`; tạo tài khoản learner test riêng, đọc email OTP ở Mailpit `http://localhost:58025`.

Chạy proxy local trong terminal riêng:

```bash
backend/.venv/bin/python scripts/payment_callback_proxy.py
```

Chỉ sau khi đồng ý mở callback ra Internet, chạy trong terminal khác:

```bash
cloudflared tunnel --no-autoupdate --url http://127.0.0.1:58080 --loglevel info
```

Không dùng debug log. Quick Tunnel tạo origin HTTPS tạm thời; origin đổi khi khởi động lại, phải cập nhật cấu hình và IPN đã đăng ký. Chỉ public trang thông báo và callback VNPay nêu trên; giữ proxy cùng tunnel chạy trong suốt UAT.

Sau khi có origin HTTPS thực, cập nhật `FF_SANDBOX_PUBLIC_API_URL` trong file local, chỉ ghi origin, không thêm `/api` hoặc query. Không thay bằng URL ví dụ.

Thông tin đăng ký merchant:

| Trường | Giá trị |
| --- | --- |
| Website / thương hiệu | FocusFlow |
| Email | Tài khoản Gmail đã được người dùng chỉ định trong profile Chrome |
| Địa chỉ website | Origin HTTPS của proxy callback |
| IPN URL | Origin HTTPS đó + `/api/v1/account/billing/webhooks/vnpay` |

Form chính thức được mở từ link Đăng ký của merchant portal tại `https://pay.vnpaytest.vn/dev-registration`. Form có CAPTCHA; người dùng hoàn tất bước xác minh khi các URL đã sẵn sàng. Chưa gửi đăng ký, chưa nhận credentials mới. Nếu nhận khóa mới, xác nhận đúng merchant rồi thay cặp VNPay sandbox trong file local; không trộn TMN code cũ với hash secret mới.

## Preflight và bật UAT có chủ đích

```bash
PYTHONPATH=backend backend/.venv/bin/python scripts/payment_sandbox.py inventory vnpay --env-file outputs/payment-sandbox.env.local
PYTHONPATH=backend backend/.venv/bin/python scripts/payment_sandbox.py preflight vnpay --env-file outputs/payment-sandbox.env.local
```

`inventory` chỉ báo có/thiếu. `preflight` kiểm cú pháp cấu hình local, không gọi mạng, không chứng minh credentials hợp lệ hoặc callback public truy cập được.

Sau khi stack/callback sẵn sàng, bật UI UAT bằng `FF_SANDBOX_BILLING_RELEASE_MODE=PAID_ENABLED` trong file local và chạy lại lệnh Compose `up -d` để recreate backend. `FF_SANDBOX_ENABLE` chỉ điều khiển standalone CLI, không điều khiển UI.

Tạo checkout từ UI để có `payment_transactions` trong DB. Standalone CLI là adapter smoke, không tạo transaction trong FocusFlow và không chứng minh nâng Premium. Tuyệt đối không dùng số liệu smoke thay cho checkout → IPN → settlement → Premium E2E.

Khi thử nghiệm xong, trả UI về `FREE_BETA`, giữ CLI opt-in `0`, đóng tunnel và proxy. Không xóa volume nếu còn cần bằng chứng kiểm thử.

## Kết quả kiểm chứng đợt cấu hình

- **67 passed**: runner/configuration, giới hạn ingress, query bytes, cookie/auth isolation, upstream failures, gateway adapter/policy hiện có. JUnit: `artifacts/quality/payment-sandbox-configuration.xml`.
- Compose `config --quiet` đạt với file local thực; test Compose dùng keys giả chứng minh không lấy các keys production từ environment chung, port loopback và volume/DB riêng.
- Ruff/format backend đạt; `mypy --strict src` đạt 351 source files; import-linter: **5 kept, 0 broken**. Hai script mới cũng đạt mypy strict và ruff/format theo cấu hình backend.
- Nhóm `tests/unit/account` rộng hơn: **187 passed, 9 failed**. Một ca cần PostgreSQL bị `PermissionError`; tám ca auth trả `RATE_LIMITER_UNAVAILABLE` vì Redis không truy cập được. JUnit: `artifacts/quality/payment-account-unit.xml`. Không sửa/tắt kiểm soát bảo mật để làm xanh các ca này.
- Virtualenv hiện dùng Python **3.14.6**; container mục tiêu Python **3.12** chưa build/chạy.
- Docker CLI/Compose đọc được cấu hình, nhưng Docker daemon socket bị từ chối quyền truy cập trong phiên này. Vì vậy chưa chạy build/start, migration, DB integration hay E2E; chưa khởi động proxy/tunnel hoặc gọi gateway.

Đợt này chỉ đưa cấu hình và công cụ sandbox vào workspace thật. Số liệu 97 passed và các adapter fixes PAY-01/PAY-02 trong báo cáo của bản sao trước đó không phải kết quả của workspace này; các thay đổi adapter đó chưa được áp dụng trong đợt cấu hình này.

## Quyết định tài liệu

Ghi chú `references/security.md` cũ mô tả webhook HMAC-SHA256 chung và xử lý EXPIRED khác feature spec đã Approved. Giữ code/contract của `specs/001-multi-gateway-billing/spec.md`: VNPay HMAC-SHA512, đường callback per-provider và late settlement theo BR-PAY-05. Cần cập nhật ghi chú cũ trong một công việc tài liệu riêng; đợt cấu hình này không sửa SRS/ADR hoặc chính sách thanh toán.
