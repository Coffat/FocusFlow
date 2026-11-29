# API & Webhook Contracts: Multi-Gateway Billing

**Feature ID**: `001-multi-gateway-billing`  
**Contract Source of Truth**: FastAPI OpenAPI 3.1 -> `frontend/src/app/core/api/schema.d.ts` (regenerated via `npm run api:gen`; no hand-written frontend interfaces).

---

## 1. Learner Billing API (`/api/v1/account/billing`)

All authenticated learner routes use HttpOnly cookie JWT (`withCredentials: true`) and enforce IDOR ownership (`tx.user_id == current_user.id`, returning `404` otherwise).

### 1.1. `GET /api/v1/account/billing/config` (Public)
Returns billing release mode, plans, and per-method availability.

**Response `200 OK` (`BillingConfigResponseDTO`)**:
```json
{
  "release_mode": "PAID_ENABLED",
  "checkout_enabled": true,
  "mock_confirm_enabled": false,
  "disabled_reason": null,
  "plans": [
    { "plan_code": "PREMIUM_MONTHLY", "amount_vnd": 99000, "currency": "VND", "duration_days": 30 },
    { "plan_code": "PREMIUM_YEARLY", "amount_vnd": 990000, "currency": "VND", "duration_days": 365 }
  ],
  "available_methods": [
    {
      "method": "VIETQR",
      "provider": "PAYOS",
      "enabled": true,
      "disabled_reason": null,
      "display_name": "VietQR — Chuyển khoản ngân hàng 24/7",
      "description": "Quét mã QR bằng ứng dụng ngân hàng Việt Nam",
      "is_mock": false
    },
    {
      "method": "MOMO",
      "provider": "MOMO",
      "enabled": true,
      "disabled_reason": null,
      "display_name": "Ví MoMo",
      "description": "Thanh toán nhanh qua ứng dụng Ví MoMo",
      "is_mock": false
    },
    {
      "method": "VNPAY",
      "provider": "VNPAY",
      "enabled": false,
      "disabled_reason": "PAYMENT_METHOD_UNCONFIGURED",
      "display_name": "VNPay — ATM / QR / Thẻ quốc tế",
      "description": "Cổng thanh toán VNPay",
      "is_mock": false
    }
  ]
}
```

### 1.2. `POST /api/v1/account/billing/checkout` (Learner)
Creates a new 15-minute `PENDING` checkout, reuses an active `PENDING` order if `(plan_code, payment_method)` matches, or auto-cancels an existing `PENDING` order when switching plan or method.

**Request (`CreateCheckoutRequestDTO`)**:
```json
{
  "plan_code": "PREMIUM_MONTHLY",
  "payment_method": "VIETQR"
}
```

**Response `200 OK` / `201 Created` (`CheckoutResponseDTO`)**:
```json
{
  "transaction_id": "uuid",
  "transaction_ref": "FF-PM-8A1B2C3D",
  "plan_code": "PREMIUM_MONTHLY",
  "payment_method": "VIETQR",
  "gateway_provider": "PAYOS",
  "amount_vnd": 99000,
  "currency": "VND",
  "status": "PENDING",
  "expires_at": "2026-11-27T15:00:00Z",
  "checkout_url": "https://pay.payos.vn/web/...",
  "qr_code_url": "https://img.vietqr.io/image/970422-123456789-compact2.png?...",
  "qr_code_data": "000201010212...",
  "payment_instructions": {
    "bank_bin": "970422",
    "bank_name": "MB Bank",
    "bank_account_number": "123456789",
    "bank_account_name": "FOCUSFLOW",
    "transfer_content": "FF PM 8A1B2C",
    "deeplink": null
  },
  "is_mock_provider": false,
  "reused_pending": false
}
```

### 1.3. `GET /api/v1/account/billing/transactions?limit=50` (Learner)
Returns `list[PaymentTransactionDTO]` sorted `created_at DESC`, including `payment_method`, `plan_code`, `expires_at`, `checkout_url`, `qr_code_url`, `payment_instructions`, `late_payment_reconciled`, `manual_reconciled`, and `failure_reason`.

### 1.4. `GET /api/v1/account/billing/transactions/{transaction_id}` (Learner, IDOR -> `404`)
Returns `PaymentTransactionDTO` for `/checkout` 4-second polling.

### 1.5. `GET /api/v1/account/billing/transactions/by-ref/{transaction_ref}` (Learner, IDOR -> `404`)
Returns `PaymentTransactionDTO` for `/billing/result` server-side verification after gateway redirect.

### 1.6. `POST /api/v1/account/billing/transactions/{transaction_id}/cancel` (Learner, IDOR -> `404`)
Transitions `PENDING -> CANCELLED` (best-effort PayOS link cancellation if `provider_order_id` exists). Returns `409 INVALID_PAYMENT_STATE_TRANSITION` if transaction is not `PENDING`.

### 1.7. `POST /api/v1/account/billing/mock-confirm/{transaction_id}` (Learner, `dev`/`test`/`local` mock only)
Settles a `MOCK` transaction in offline/E2E tests. Returns `403` whenever `mock_confirm_enabled=false` (always `false` in `staging`/`production`).

---

## 2. Payment Gateway Webhooks / IPN (CSRF-Exempt, Rate-Limited)

All webhook endpoints are exempt from CSRF middleware and verify cryptographic HMAC signatures using `hmac.compare_digest` before any state mutation.

### 2.1. PayOS Webhook — `POST /api/v1/account/billing/webhooks/payos`
- **Signature Verification**:
  1. Extract `data = body["data"]` and `signature = body["signature"]`.
  2. Sort all keys of `data` alphabetically; format each entry as `f"{k}={'' if v is None else v}"` joined by `&`.
  3. Compute `HMAC-SHA256(PAYOS_CHECKSUM_KEY, canonical_string).hexdigest()` and compare with `signature` via `hmac.compare_digest`.
- **Webhook Registration Ping**: Valid test ping payload returns `200 {"success": true}` with no DB writes.
- **Lookup & Settlement**: Lookup by `(gateway_provider='PAYOS', provider_order_id=str(data["orderCode"]))` with `FOR UPDATE`. Verify `amount == tx.amount_vnd`. `code == "00"` & `body["success"] == True` -> `PAID`; cancel/failure codes -> `CANCELLED`/`FAILED`.
- **Response**: `200 OK` `{"success": true}` (invalid signature -> `401`).

### 2.2. MoMo IPN — `POST /api/v1/account/billing/webhooks/momo`
- **Signature Verification**:
  1. Construct fixed 13-field canonical string:
     `accessKey={MOMO_ACCESS_KEY}&amount={amount}&extraData={extraData}&message={message}&orderId={orderId}&orderInfo={orderInfo}&orderType={orderType}&partnerCode={partnerCode}&payType={payType}&requestId={requestId}&responseTime={responseTime}&resultCode={resultCode}&transId={transId}`
  2. Compute `HMAC-SHA256(MOMO_SECRET_KEY, canonical_string).hexdigest()` and compare with `body["signature"]` via `hmac.compare_digest`.
- **Lookup & Settlement**: Lookup by `transaction_ref = orderId` (`FOR UPDATE`). Verify `int(amount) == tx.amount_vnd`. `resultCode == 0` -> `PAID` (`provider_txn_id = str(transId)`); non-zero -> `FAILED` or `CANCELLED`.
- **Response**: `204 No Content` on accepted/idempotent processing (invalid signature -> `401`).

### 2.3. VNPay IPN — `GET /api/v1/account/billing/webhooks/vnpay`
- **Signature Verification**:
  1. Filter query parameters excluding `vnp_SecureHash` and `vnp_SecureHashType`.
  2. Sort remaining keys alphabetically; build `f"{quote_plus(k)}={quote_plus(v)}"` joined by `&`.
  3. Compute `HMAC-SHA512(VNPAY_HASH_SECRET, canonical_string).hexdigest()` and compare case-insensitively with `vnp_SecureHash` via `hmac.compare_digest`.
- **Lookup & Settlement**:
  - Invalid checksum -> `200 {"RspCode": "97", "Message": "Invalid signature"}`.
  - Missing order (`vnp_TxnRef`) -> `200 {"RspCode": "01", "Message": "Order not found"}`.
  - Already `PAID` -> `200 {"RspCode": "02", "Message": "Order already confirmed"}`.
  - `int(vnp_Amount) != tx.amount_vnd * 100` -> `200 {"RspCode": "04", "Message": "Invalid amount"}`.
  - `vnp_ResponseCode == "00"` and `vnp_TransactionStatus == "00"` -> settle `PAID` (`provider_txn_id = vnp_TransactionNo`), return `200 {"RspCode": "00", "Message": "Confirm Success"}`.
  - Other failure codes -> mark `FAILED`/`CANCELLED`, return `200 {"RspCode": "00", "Message": "Confirm Success"}`.

### 2.4. Legacy Webhook — `POST /api/v1/account/billing/webhook`
- Retained for backward compatibility (`X-Webhook-Timestamp` + `X-Webhook-Signature` HMAC-SHA256).

---

## 3. Admin Billing & Reconciliation API (`UC-27`, `/api/v1/admin/billing`)

Protected by dual-layer RBAC: presentation `get_current_admin_user` dependency **and** explicit `actor.role == "ADMIN"` verification inside each use case (`403 Forbidden` otherwise).

### 3.1. `GET /api/v1/admin/billing/transactions`
- **Query Params**: `status` (`PENDING|PAID|EXPIRED|FAILED|CANCELLED`), `payment_method` (`VIETQR|MOMO|VNPAY`), `search` (matches `transaction_ref` / email / `bank_ref_code`), `limit=50`, `offset=0`.
- **Response `200 OK` (`AdminBillingTransactionListDTO`)**:
```json
{
  "items": [ { "...PaymentTransactionDTO fields + user_email + bank_ref_code + reconciliation_reason + reconciled_at..." } ],
  "total": 42,
  "summary": {
    "total_paid_vnd": 3960000,
    "paid_count": 31,
    "pending_count": 2,
    "expired_count": 7,
    "late_reconciled_count": 1,
    "manual_reconciled_count": 2
  }
}
```

### 3.2. `POST /api/v1/admin/billing/transactions/{transaction_id}/reconcile`
- **Request (`AdminReconcileRequestDTO`)**:
```json
{
  "bank_ref_code": "FT2633100099123",
  "reason": "Verified incoming VietQR transfer on MB Bank statement"
}
```
- **Behavior**: Locks transaction (`FOR UPDATE`), permits `PENDING` or `EXPIRED` -> `PAID`, sets `manual_reconciled=True`, `bank_ref_code`, `reconciliation_reason`, `reconciled_by_admin_id`, `reconciled_at`, upgrades/extends user Premium + quota `300`, appends `UserUpgradedToPremiumEvent` to `outbox_events`, and emits structured audit log.
- **Errors**: `403` non-admin, `404` unknown transaction, `409` invalid state transition (e.g., `FAILED`/`CANCELLED`).

---

## 4. Error Code Mapping

| Domain Exception | Error Code | HTTP Status |
|---|---|---|
| `BillingDisabledError` / Unconfigured | `BILLING_PROVIDER_UNCONFIGURED` / `BILLING_DISABLED` | `503` / `403` |
| `PaymentMethodUnavailableError` | `PAYMENT_METHOD_UNAVAILABLE` | `422` / `503` |
| `InvalidPaymentStateTransitionError` | `INVALID_PAYMENT_STATE_TRANSITION` | `409` |
| `PaymentGatewayError` | `PAYMENT_GATEWAY_ERROR` | `502` |
| `PaymentAmountMismatchError` | `PAYMENT_AMOUNT_MISMATCH` | `422` (VNPay IPN: `200 RspCode=04`) |
| Ownership mismatch (IDOR) | `TRANSACTION_NOT_FOUND` | `404` |
