# Phase 0 Research & Protocol Decisions: Multi-Gateway Production Billing

**Feature ID**: `001-multi-gateway-billing`  
**Scope**: Production protocols for PayOS (VietQR), MoMo API v2, VNPay v2.1.0, per-method capability gating, return URL security, and ADR-008 reconciliation.

---

## 1. Production Payment Gateway Protocol Comparison

All adapters default to **Production** endpoints via environment variables (no hardcoded sandbox hosts) and use `httpx.AsyncClient` (15s timeout) with Python stdlib `hmac` / `hashlib`.

| Attribute | VietQR (PayOS Production) | MoMo Production (API v2) | VNPay Production (v2.1.0) |
|---|---|---|---|
| **Create / Redirect URL** | `POST https://api-merchant.payos.vn/v2/payment-requests` (`PAYOS_BASE_URL`) | `POST https://payment.momo.vn/v2/gateway/api/create` (`MOMO_BASE_URL`) | `GET https://pay.vnpay.vn/vpcpay.html?...` (`VNPAY_PAYMENT_URL`) |
| **Required Credentials** | `PAYOS_CLIENT_ID`, `PAYOS_API_KEY`, `PAYOS_CHECKSUM_KEY` | `MOMO_PARTNER_CODE`, `MOMO_ACCESS_KEY`, `MOMO_SECRET_KEY`, `APP_PUBLIC_API_URL` | `VNPAY_TMN_CODE`, `VNPAY_HASH_SECRET` |
| **Provider Order ID** | Safe 64-bit positive integer `<= 9007199254740991` (UTC ms timestamp + 3 random digits, unique) | `orderId = transaction_ref`, `requestId = str(transaction_id)` | `vnp_TxnRef = transaction_ref` (<= 100 chars, alphanumeric/`-`) |
| **Request Signature** | `HMAC-SHA256(PAYOS_CHECKSUM_KEY)` over sorted `amount=...&cancelUrl=...&description=...&orderCode=...&returnUrl=...` | `HMAC-SHA256(MOMO_SECRET_KEY)` over fixed canonical `accessKey=...&amount=...&extraData=...&ipnUrl=...&orderId=...&orderInfo=...&partnerCode=...&redirectUrl=...&requestId=...&requestType=captureWallet` | `HMAC-SHA512(VNPAY_HASH_SECRET)` over alphabetically sorted `vnp_*` params encoded with `urllib.parse.quote_plus` |
| **Webhook / IPN Route** | `POST /api/v1/account/billing/webhooks/payos` | `POST /api/v1/account/billing/webhooks/momo` | `GET /api/v1/account/billing/webhooks/vnpay` |
| **Webhook Signature** | Sort all keys of `body["data"]` alphabetically, join `k=v` with `&` (`None -> ""`), `HMAC-SHA256(PAYOS_CHECKSUM_KEY)` vs `body["signature"]` via `hmac.compare_digest` | Fixed 13-field canonical string (`accessKey`, `amount`, `extraData`, `message`, `orderId`, `orderInfo`, `orderType`, `partnerCode`, `payType`, `requestId`, `responseTime`, `resultCode`, `transId`), `HMAC-SHA256(MOMO_SECRET_KEY)` vs `body["signature"]` via `hmac.compare_digest` | Drop `vnp_SecureHash` & `vnp_SecureHashType`, sort remaining query params alphabetically, `quote_plus`-encode values, `HMAC-SHA512(VNPAY_HASH_SECRET)` vs `vnp_SecureHash` via `hmac.compare_digest` |
| **Required HTTP Response** | `200 OK` `{"success": true}` (including PayOS webhook URL registration ping) | `204 No Content` | `200 OK` `{"RspCode": "00"\|"01"\|"02"\|"04"\|"97"\|"99", "Message": "..."}` |

---

## 2. Gateway-Specific Production Details

### 2.1. PayOS (VietQR)
- **Headers**: `x-client-id: PAYOS_CLIENT_ID`, `x-api-key: PAYOS_API_KEY`.
- **Transfer Description**: Maximum **25 ASCII characters**, no diacritics (e.g., `FF PM 8A1B2C`) to prevent Vietnamese banking truncation.
- **Expiry**: `expiredAt` is a Unix timestamp in **seconds** equal to `int((now + 15m).timestamp())`.
- **QR Image Rendering (Zero Frontend Dependencies)**: PayOS returns `bin`, `accountNumber`, `accountName`, `qrCode` (raw EMVCo string), and `checkoutUrl`. The adapter builds `qr_code_url` using VietQR's standard image endpoint:
  `https://img.vietqr.io/image/{bin}-{accountNumber}-compact2.png?amount={amount}&addInfo={description}&accountName={accountName}`.
- **Cancellation**: `POST {PAYOS_BASE_URL}/v2/payment-requests/{orderCode}/cancel` invoked best-effort when the learner cancels a `PENDING` order or switches plan/method.
- **Webhook Ping Handling**: PayOS sends a test ping payload when registering the webhook URL on Merchant Portal; the endpoint must return `200 {"success": true}` without mutating transactions.

### 2.2. MoMo Payment Gateway API v2
- **Request Fields**: `requestType = "captureWallet"`, `lang = "vi"`, `autoCapture = True`, `orderExpireTime = 15` (minutes), `ipnUrl = "{APP_PUBLIC_API_URL}/api/v1/account/billing/webhooks/momo"`, `redirectUrl = "{FRONTEND_URL}/billing/result?ref={transaction_ref}"`.
- **Outputs**: Captures `payUrl` -> `checkout_url`, `qrCodeUrl` -> `qr_code_data`, and `deeplink` -> `payment_instructions.deeplink`.
- **IPN Settlement**: `resultCode == 0` maps to `PAID`; non-zero maps to `CANCELLED` or `FAILED` (recording `message`/`resultCode` in `failure_reason`). Must return `204 No Content` so MoMo stops retrying.

### 2.3. VNPay Payment Gateway v2.1.0
- **Amount Scaling**: `vnp_Amount = amount_vnd * 100`. Verification on IPN checks `int(params["vnp_Amount"]) == tx.amount_vnd * 100`.
- **Timezone Requirement**: `vnp_CreateDate` and `vnp_ExpireDate` **must** be formatted in `Asia/Ho_Chi_Minh` (`UTC+7`, `YYYYMMDDHHmmss`) using `zoneinfo.ZoneInfo("Asia/Ho_Chi_Minh")`, regardless of server UTC timezone.
- **Client IP**: `vnp_IpAddr` extracted from `X-Forwarded-For` (first hop) or `request.client.host`, defaulting to `127.0.0.1` if absent.
- **Success Condition**: Both `vnp_ResponseCode == "00"` and `vnp_TransactionStatus == "00"` are required for `PAID`.
- **IPN RspCode Matrix**:
  - `00`: Confirm Success (newly settled or failure recorded)
  - `01`: Order not found
  - `02`: Order already confirmed (idempotent replay on `PAID`)
  - `04`: Invalid amount
  - `97`: Invalid signature / checksum
  - `99`: Unknown error

---

## 3. Architectural Decisions

### Decision 1: Per-Method Fail-Closed Capability Gating & Gateway Registry
- Replace single `PaymentProviderPort` resolution with `PaymentGatewayPort` (async `create_checkout`, `cancel_checkout`, `verify_and_parse_webhook`) and `PaymentGatewayRegistryPort` mapping `PaymentMethod ("VIETQR" | "MOMO" | "VNPAY")` to its adapter.
- `resolve_billing_capabilities(settings)` evaluates each method independently against `BILLING_RELEASE_MODE`, `PAYMENT_PROVIDER`, `BILLING_ENABLED_METHODS`, and required credentials:
  - `FREE_BETA`: `checkout_enabled = False`, all methods disabled.
  - `PAID_ENABLED` + `PAYMENT_PROVIDER=local_mock`: enables all 3 methods as `is_mock=True` **only** when `environment in DEV_TEST_ENVIRONMENTS`; **fails closed** in `staging`/`production`.
  - `PAID_ENABLED` + live mode: enables only methods listed in `BILLING_ENABLED_METHODS` whose production credentials are non-empty (`VIETQR`: 3 PayOS keys; `MOMO`: 3 MoMo keys + `APP_PUBLIC_API_URL`; `VNPAY`: 2 VNPay keys). If zero methods are enabled, fails closed globally with `BILLING_PROVIDER_UNCONFIGURED`.

### Decision 2: Untrusted Browser Return URLs
- Redirects to `/billing/result` from PayOS/MoMo/VNPay carry user-modifiable query parameters.
- Frontend extracts only the reference identifier (`ref`, `vnp_TxnRef`, or `orderId`) and queries `GET /api/v1/account/billing/transactions/by-ref/{ref}` (polling up to 30 seconds if `status == PENDING` while IPN is in flight). Only server-verified state drives the UI.

### Decision 3: Outbox Relay Handler Registration
- `shared_kernel` Outbox `relay.py` marks events with no registered handler as `FAILED (NO_HANDLER_REGISTERED)`.
- Therefore, both `UserUpgradedToPremiumEvent` (notification handler in `account`) and `UserDowngradedToFreeEvent` (EDF pause consumer in `planning` + notification handler in `account`) MUST be registered before deployment/emission.

### Decision 4: ADR-008 Webhook Path Reconciliation
- `docs/decisions/ADR-008-security-architecture-and-tokens.md` lists `/api/v1/billing/webhooks/payment`, while existing implementation and tests use `/api/v1/account/billing/webhook`.
- **Resolution**: Keep `POST /api/v1/account/billing/webhook` intact for backward compatibility with existing integration tests, add canonical gateway endpoints `/api/v1/account/billing/webhooks/{payos,momo,vnpay}`, exempt all four webhook paths from CSRF middleware, enforce rate limiting and cryptographic HMAC verification on each, and record a follow-up update to ADR-008.
