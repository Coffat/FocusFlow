# Feature Specification: Multi-Gateway Production Billing (VietQR / MoMo / VNPay) & Subscription Lifecycle

**Feature Branch**: `release/free-beta-rc`  
**Feature ID**: `001-multi-gateway-billing`  
**Status**: Approved  
**References**:
- SRS v1.3 (`docs/srs/srs-v1.3.md`): `UC-04`, `UC-05`, `UC-06` (`UC-ACC-06..10`), `UC-27` (`UC-ADM-04`), `FR-QUOTA-001..002`, `FR-ADM-002..003`, `FR-PROFILE-002`, `BUSR-05`, `BUSR-07`, `BUSR-10`, `BUSR-11`, `BR-PAY-02`, `BR-PAY-03`, `BR-PAY-05`, `BR-QUOTA-04`, `OS-02`
- ADRs: `ADR-001`, `ADR-002`, `ADR-003`, `ADR-004`, `ADR-007`, `ADR-008`

---

## 1. Overview & Scope

Deliver end-to-end **Production Multi-Gateway Billing** and **Subscription Lifecycle Management** across the FocusFlow backend (`account`, `planning`, `shared_kernel`) and Angular frontend (`/checkout`, `/billing/result`, `/settings`, `/pricing`, `/admin`):

1. **Three Production Payment Methods** (independently gated by production credentials; no hardcoded sandbox URLs):
   - **VietQR** via PayOS Production (`https://api-merchant.payos.vn`) — live QR image + copyable bank transfer details + `HMAC-SHA256` webhook.
   - **MoMo** via MoMo Payment Gateway API v2 Production (`https://payment.momo.vn`) — `captureWallet` redirect/deeplink + `HMAC-SHA256` IPN (`HTTP 204`).
   - **VNPay** via VNPay Payment Gateway v2.1.0 Production (`https://pay.vnpay.vn/vpcpay.html`) — `HMAC-SHA512` signed redirect URL (`Asia/Ho_Chi_Minh`, `amount * 100`) + `GET` IPN (`RspCode` JSON).
2. **Offline/CI Mock Isolation**: `LocalMockPaymentAdapter` supports all three methods (`VIETQR`, `MOMO`, `VNPAY`) strictly inside `dev`/`test`/`local` environments and is fail-closed in `staging`/`production`.
3. **Full Billing Lifecycle**: single active `PENDING` order rule (`BR-PAY-02`), cumulative expiry extension (`BR-PAY-03`), controlled late payment reconciliation (`BR-PAY-05`), automated Taskiq jobs (`UC-ACC-08`, `UC-ACC-09`, `UC-ACC-10` with cross-context EDF roadmap pausing), and Admin manual reconciliation (`UC-27`).
4. **Dedicated Frontend Checkout & Management**: `/checkout`, server-verified `/billing/result`, `/settings` subscription/history panel, `/pricing` routing, and `/admin` reconciliation tab.

### Spec Notes & Documented Deltas
- **Plans**: SRS use-case specs define `PREMIUM_MONTHLY` (`99,000 VND / 30 days`). The existing codebase also supports `PREMIUM_YEARLY` (`990,000 VND / 365 days`). Both plans are retained.
- **Webhook Path (ADR-008)**: ADR-008 references `/api/v1/billing/webhooks/payment`, while existing code uses `/api/v1/account/billing/webhook`. This feature retains `/api/v1/account/billing/webhook` for backward compatibility and adds per-gateway routes `/api/v1/account/billing/webhooks/{payos,momo,vnpay}`. ADR-008 requires a follow-up note after implementation.

---

## 2. User Stories & Acceptance Scenarios

### US-1 (P1): Multi-Gateway Checkout & Per-Method Capability Gating
**As a** Learner, **I want** to select a Premium plan (Monthly or Yearly) and pay via an available Vietnamese payment method (VietQR, MoMo, or VNPay) on `/checkout`, **so that** I can upgrade securely using my preferred payment channel.

**Acceptance Scenarios**:
1. **Given** `BILLING_RELEASE_MODE=PAID_ENABLED` and only PayOS credentials are configured, **When** the learner opens `/checkout` (calling `GET /api/v1/account/billing/config`), **Then** `VIETQR` is enabled and selectable while `MOMO` and `VNPAY` are hidden/disabled with clear unavailable reasons.
2. **Given** `BILLING_RELEASE_MODE=PAID_ENABLED` in production and zero gateways have valid credentials, **When** `/config` or `/checkout` is called, **Then** the system fails closed (`checkout_enabled=false`, `BILLING_PROVIDER_UNCONFIGURED`).
3. **Given** the learner selects `PREMIUM_MONTHLY` + `VIETQR`, **When** `POST /api/v1/account/billing/checkout` succeeds, **Then** `/checkout` renders the real VietQR `<img>`, displays bank name/account number/account holder/amount/transfer memo with per-field Copy buttons (Toast + `aria-live`), shows a timestamp-based `15:00` countdown, and polls `GET /transactions/{id}` every 4 seconds.
4. **Given** the learner selects `MOMO` or `VNPAY`, **When** checkout succeeds, **Then** `/checkout` shows order summary, `15:00` countdown, and a primary redirect CTA to `checkout_url` (plus MoMo app deeplink when provided).
5. **Given** `BILLING_RELEASE_MODE=FREE_BETA`, **When** the learner clicks upgrade in `/settings`, **Then** Free Beta notice is shown and `/checkout` does not allow paid order creation.

### US-2 (P1): Authenticated Webhook/IPN Settlement & Cumulative Renewal
**As a** System, **I want** to verify gateway webhooks/IPNs cryptographically and upgrade the learner atomically and idempotently, **so that** paid learners receive Premium immediately without double-granting or spoofed upgrades.

**Acceptance Scenarios**:
1. **Given** a `PENDING` transaction, **When** PayOS (`POST /webhooks/payos`), MoMo (`POST /webhooks/momo`), or VNPay (`GET /webhooks/vnpay`) sends a valid signed success callback with matching amount, **Then** inside one `AsyncUnitOfWork` (`SELECT ... FOR UPDATE`), the transaction becomes `PAID`, `users.tier = 'PREMIUM'`, `users.premium_expires_at = MAX(premium_expires_at, now) + 30d|365d` (`BR-PAY-03`), `ai_quotas.monthly_limit = 300`, and `UserUpgradedToPremiumEvent` is inserted into `outbox_events`.
2. **Given** the same valid webhook arrives 5 times concurrently or sequentially, **When** processed, **Then** Premium duration is extended exactly once (idempotent) and the gateway receives its required success response (`200 {"success": true}` for PayOS, `204` for MoMo, `200 {"RspCode": "00"|"02"}` for VNPay).
3. **Given** an invalid HMAC signature or tampered payload, **When** sent to any webhook endpoint, **Then** no DB state changes occur and the request is rejected (`401`/`403` for PayOS/MoMo; `200 {"RspCode": "97", "Message": "Invalid signature"}` for VNPay).
4. **Given** an active Premium learner with 10 days remaining renews `PREMIUM_MONTHLY`, **When** payment settles, **Then** `premium_expires_at` becomes `old_expires_at + 30 days` (40 days total from now).

### US-3 (P1): Single Active Pending Order, Switch Auto-Cancel, User Cancel & Expiry Sweeper (`BR-PAY-02`, `UC-ACC-08`)
**As a** Learner, **I want** predictable handling when I revisit checkout, switch payment methods/plans, cancel an order, or let it expire after 15 minutes, **so that** I never end up with conflicting unpaid orders.

**Acceptance Scenarios**:
1. **Given** the learner has a non-expired `PENDING` transaction for `(PREMIUM_MONTHLY, VIETQR)`, **When** they submit `POST /checkout` with the same `(PREMIUM_MONTHLY, VIETQR)`, **Then** the existing transaction is reused (`reused_pending=true`).
2. **Given** the learner has a `PENDING` transaction for `(PREMIUM_MONTHLY, VIETQR)`, **When** they submit `POST /checkout` for `MOMO` or `PREMIUM_YEARLY`, **Then** the old transaction is marked `CANCELLED` (with best-effort PayOS link cancellation if applicable) and a new 15-minute `PENDING` transaction is created.
3. **Given** a `PENDING` transaction owned by the learner, **When** they call `POST /transactions/{id}/cancel`, **Then** it transitions to `CANCELLED` (and triggers best-effort PayOS cancel). Calling cancel on a non-`PENDING` transaction returns `409`.
4. **Given** a `PENDING` transaction past `expires_at`, **When** Taskiq job `sweep_expired_pending_payments` (`*/5 * * * *`) runs, **Then** it marks overdue rows `EXPIRED` in batches using `FOR UPDATE SKIP LOCKED`.

### US-4 (P2): Server-Verified Redirect Result & Settings Billing History
**As a** Learner returning from MoMo/VNPay/PayOS, **I want** FocusFlow to verify my real transaction status with the backend and show my subscription expiry and payment history in `/settings`, **so that** I can trust my upgrade status and manage pending payments.

**Acceptance Scenarios**:
1. **Given** the learner is redirected to `/billing/result?ref=FF-PM-...` (or with `vnp_TxnRef`/`orderId`), **When** the page loads, **Then** the UI ignores URL status params and calls `GET /api/v1/account/billing/transactions/by-ref/{ref}`.
2. **Given** the IPN has not arrived yet (`status == PENDING`), **When** `/billing/result` loads, **Then** the UI displays a verifying state and polls for up to 30 seconds before guiding the user to check `/settings` or contact support.
3. **Given** the learner visits `/settings`, **Then** they see their current tier, `premium_expires_at` (if `PREMIUM`), a renewal/upgrade button wired to `/config`, and a PrimeNG table of payment transactions with Resume/Cancel actions on `PENDING` rows.

### US-5 (P2): Monthly AI Quota Reset (`UC-ACC-09`) & Automated Expiry Downgrade with EDF Pausing (`UC-ACC-10`)
**As a** System, **I want** to reset monthly AI quotas on the 1st of each month without rollover and downgrade expired Premium users daily while keeping their 3 highest-priority roadmaps active, **so that** tier entitlements remain enforced automatically.

**Acceptance Scenarios**:
1. **Given** 00:00 UTC on the 1st of the month, **When** `reset_monthly_ai_quotas` runs, **Then** `used_calls` resets to `0`, cycle boundaries advance, and `monthly_limit` remains `30` (`FREE`) or `300` (`PREMIUM`) with no unused-call rollover (`BR-QUOTA-04`).
2. **Given** a `PREMIUM` user whose `premium_expires_at < now` has 5 `ACTIVE` roadmaps, **When** `downgrade_expired_premium_users` (`10 0 * * *`) runs, **Then** `account` sets `tier = 'FREE'`, `ai_quotas.monthly_limit = 30`, and emits `UserDowngradedToFreeEvent` in `outbox_events` in the same transaction.
3. **Given** `UserDowngradedToFreeEvent` is relayed to `planning`, **When** `HandleUserDowngradedToFreeEventUseCase` runs idempotently via `processed_events`, **Then** all `ACTIVE` roadmaps are sorted by EDF (`target_date ASC NULLS LAST`, tie-break `last_study_activity_at DESC NULLS LAST`, `created_at DESC`), the top 3 stay `ACTIVE`, the remaining 2 are paused (`roadmap.pause(now)` without incrementing `reschedule_count`, `BUSR-07`), and `schedule_change_logs` records `trigger_type = "TIER_DOWNGRADE_EDF"`.
4. **Given** `UserUpgradedToPremiumEvent` or `UserDowngradedToFreeEvent` is relayed in `account`, **Then** an in-app notification row is created in `notifications`.

### US-6 (P2): Admin Manual Reconciliation & Revenue Overview (`UC-27`)
**As an** Admin, **I want** to filter all billing transactions, inspect summary revenue metrics, and manually reconcile a `PENDING` or `EXPIRED` transaction using a bank statement reference, **so that** edge-case bank transfers can be resolved with an audit trail.

**Acceptance Scenarios**:
1. **Given** an authenticated `ADMIN` on `/admin`, **When** they query `GET /api/v1/admin/billing/transactions` with optional `status`, `payment_method`, `search`, `limit`, `offset`, **Then** they receive paginated transactions plus summary metrics (`total_paid_vnd`, `paid_count`, `pending_count`, `expired_count`, `late_reconciled_count`, `manual_reconciled_count`).
2. **Given** a `PENDING` or `EXPIRED` transaction, **When** an `ADMIN` calls `POST /api/v1/admin/billing/transactions/{id}/reconcile` with `{bank_ref_code, reason}`, **Then** the transaction transitions to `PAID` with `manual_reconciled=true`, `reconciled_by_admin_id`, `reconciled_at`, upgrades/extends Premium + quota 300, emits `UserUpgradedToPremiumEvent`, and emits a structured audit log.
3. **Given** a non-admin learner calls any `/api/v1/admin/billing/*` endpoint, **Then** access is denied with `403 Forbidden` (enforced at both presentation dependency and use-case layer).

---

## 3. Functional & Business Rule Traceability Matrix

| SRS / Business Rule | Requirement Summary | Realization |
|---|---|---|
| `UC-04` / `UC-05` / `UC-06` (`UC-ACC-06..07`) | Checkout, QR/Gateway flow, webhook confirmation | `CreateBillingCheckoutUseCase`, `SettlePaymentTransactionUseCase`, `/checkout`, `/billing/result` |
| `BR-PAY-02` | At most 1 active `PENDING` order per user (15m TTL) | Row lock `FOR UPDATE`, reuse same `(plan, method)` or auto-cancel old `PENDING` |
| `BR-PAY-03` | Cumulative Premium duration extension | `compute_extended_premium_expiry` (`MAX(current, now) + 30d/365d`) |
| `BR-PAY-05` | Controlled late payment (`EXPIRED -> PAID`) | `SettlePaymentTransactionUseCase` sets `late_payment_reconciled=true` |
| `UC-ACC-08` | Expire stale `PENDING` orders after 15m | Taskiq `sweep_expired_pending_payments` (`*/5 * * * *`) |
| `UC-ACC-09` / `FR-QUOTA-001..002` / `BR-QUOTA-04` | Monthly AI quota reset (no rollover; Free=30, Premium=300) | Taskiq `reset_monthly_ai_quotas` (`0 0 1 * *`) |
| `UC-ACC-10` / `BUSR-05` / `BUSR-07` | Daily Premium expiry downgrade + EDF keep top 3 active roadmaps without incrementing `reschedule_count` | Taskiq `downgrade_expired_premium_users` (`10 0 * * *`) + `UserDowngradedToFreeEvent` -> `planning` consumer |
| `UC-27` (`UC-ADM-04`) / `FR-ADM-002..003` | Admin transaction list, revenue summary, manual reconciliation | `/api/v1/admin/billing/*`, `AdminReconcilePaymentUseCase`, `/admin` billing panel |
| `FR-PROFILE-002` | Block account deletion when user has active `PENDING` payment | Guard check in `account` delete-account use case |
| `BUSR-10` / `BUSR-11` / `OS-02` | Idempotent webhooks, HMAC verification, no secret/PII leakage | `hmac.compare_digest`, `FOR UPDATE`, `SENSITIVE_KEYS` redaction |

---

## 4. Payment Transaction State Machine

```mermaid
stateDiagram-v2
    [*] --> PENDING: POST /checkout (TTL 15m)
    PENDING --> PAID: Valid Webhook/IPN (exact amount)
    PENDING --> FAILED: Gateway Webhook/IPN failed
    PENDING --> CANCELLED: User cancel / switch method-plan / Gateway cancel
    PENDING --> EXPIRED: Taskiq Sweeper (now > expires_at)
    EXPIRED --> PAID: Valid Late Payment Webhook (late_payment_reconciled=true)
    PENDING --> PAID: Admin Manual Reconcile (manual_reconciled=true)
    EXPIRED --> PAID: Admin Manual Reconcile (manual_reconciled=true)
    PAID --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

| From | To | Trigger | Flags / Side Effects |
|---|---|---|---|
| `None` | `PENDING` | `POST /checkout` | `expires_at = now + 15m` |
| `PENDING` | `PAID` | Valid gateway webhook/IPN | Upgrade/extend Premium, quota `300`, emit `UserUpgradedToPremiumEvent` |
| `PENDING` | `FAILED` | Gateway failure webhook/IPN | Persist `failure_reason`; never downgrade already-`PAID` |
| `PENDING` | `CANCELLED` | User cancel, plan/method switch, or gateway cancel webhook | Best-effort remote cancel on PayOS |
| `PENDING` | `EXPIRED` | `sweep_expired_pending_payments` (`now > expires_at`) | Batched `FOR UPDATE SKIP LOCKED` |
| `EXPIRED` | `PAID` | Valid late webhook (`BR-PAY-05`) | `late_payment_reconciled = true`, upgrade/extend Premium + Outbox |
| `PENDING` / `EXPIRED` | `PAID` | Admin manual reconcile (`UC-27`) | `manual_reconciled = true`, `bank_ref_code`, `reconciliation_reason`, `reconciled_by_admin_id`, `reconciled_at`, audit log + Outbox |
| `PAID` | `PAID` | Duplicate webhook / replay | Idempotent no-op (do not re-extend `premium_expires_at`) |

---

## 5. Edge Cases & Security Invariants

- **Amount or Currency Mismatch**: Reject settlement (`PaymentAmountMismatchError`), persist discrepancy metadata (`failure_reason = "DISCREPANCY_HOLD"` / mismatch note) without upgrading tier; VNPay IPN returns `RspCode: "04"`.
- **Gateway Network/5xx Error During Checkout**: Return `502 PAYMENT_GATEWAY_ERROR` with correlation ID; do not persist orphaned `PENDING` records.
- **Account Deletion Guard (`FR-PROFILE-002`)**: Reject account deletion while the learner has any `PENDING` transaction.
- **IDOR Protection**: All learner transaction endpoints (`GET /{id}`, `GET /by-ref/{ref}`, `POST /{id}/cancel`) verify `tx.user_id == current_user.id` and return `404` otherwise.
- **Mock Safety**: `POST /mock-confirm/{id}` and `PAYMENT_PROVIDER=local_mock` return `403` / fail closed outside `dev`/`test`/`local`.
- **Untrusted Browser Params**: `/billing/result` never trusts `vnp_ResponseCode`, `resultCode`, or `status` query params; backend state is the sole source of truth.
- **Secret Redaction**: PayOS, MoMo, VNPay keys, checksums, and signatures are redacted in `shared_kernel/logging.py` and never serialized to frontend responses.
- **Frontend Timer & Lifecycle**: Countdown is computed strictly from `expires_at - Date.now()` (never tick-counting); polling stops immediately on terminal status or `DestroyRef.onDestroy`.
