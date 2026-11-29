# Quickstart & Validation Guide: Multi-Gateway Billing

**Feature ID**: `001-multi-gateway-billing`  
**Safety Rule**: Automated tests (`pytest`, Vitest, Playwright) **never** call live PayOS, MoMo, or VNPay endpoints. Production adapters are validated offline using `httpx.MockTransport` and canonical signature vectors; E2E runs with `PAYMENT_PROVIDER=local_mock`.

---

## 1. Automated Backend Validation

### 1.1. Test Suites Covered
1. **Unit Tests (`backend/tests/unit/account/`)**:
   - `test_payment_policy.py`: `compute_extended_premium_expiry` (new Premium, active renewal stack, expired renewal), valid/invalid state transitions, controlled late payment (`EXPIRED -> PAID`), amount/currency mismatch detection.
   - `test_gateway_adapters.py`: `PayOSPaymentAdapter`, `MoMoPaymentAdapter`, and `VNPayPaymentAdapter` via `httpx.MockTransport` — request payload & signature generation, VietQR `img.vietqr.io` URL formatting, VNPay `Asia/Ho_Chi_Minh` timestamps + `amount * 100`, webhook HMAC verification (`HMAC-SHA256` / `HMAC-SHA512`), tamper rejection, and PayOS ping handling.
2. **Integration Tests (`backend/tests/integration/account/`)**:
   - `test_billing_integration.py` & `test_billing_webhook_security.py`:
     - Per-method capability matrix (partial credentials enable only configured gateways; prod fail-closed on zero credentials or `local_mock`).
     - Single `PENDING` order rule: reuse on same `(plan, method)`, auto-cancel old `PENDING` on switch, user cancel (`PENDING -> CANCELLED`, `409` on non-`PENDING`), `FR-PROFILE-002` account deletion block while `PENDING`.
     - Live webhook routes (`/webhooks/payos` -> `200`, `/webhooks/momo` -> `204`, `GET /webhooks/vnpay` -> `RspCode 00/01/02/04/97`), 5x concurrent replay idempotency (`FOR UPDATE`), late payment `EXPIRED -> PAID`, `FAILED`/`CANCELLED` webhooks.
     - Outbox emission (`UserUpgradedToPremiumEvent`, `UserDowngradedToFreeEvent`) & notification handler registration.
     - Taskiq jobs: `UC-ACC-08` expiry sweeper, `UC-ACC-09` monthly quota reset (no rollover), `UC-ACC-10` daily downgrade + `planning` EDF consumer keeping top 3 active roadmaps (`target_date`, tie-break `last_study_activity_at`) without incrementing `reschedule_count`.
     - Admin `UC-27` RBAC (`403` for learners), IDOR (`404`), and manual reconciliation (`PENDING`/`EXPIRED` -> `PAID`).

### 1.2. Runnable Backend Quality Gates
```bash
cd backend
alembic upgrade head
bash ../scripts/dump_schema.sh && git diff --exit-code ../docs/database/schema.sql
ruff check . && ruff format --check .
mypy --strict src
lint-imports
pytest -q
```

---

## 2. Automated Frontend Validation

### 2.1. Test Suites Covered
1. **Vitest Unit & Component Tests**:
   - `billing-checkout.store.spec.ts`: timestamp-based countdown (`expires_at - Date.now()`), polling stop on terminal state & `DestroyRef`, switching methods, error mapping.
   - `checkout-page.component.spec.ts`: VietQR `<img>` rendering, copy-to-clipboard Toast + `aria-live`, hiding/disabling unconfigured methods, cancel confirmation dialog.
   - `billing-result-page.component.spec.ts`: server-side verification via `/transactions/by-ref/{ref}` (ignoring query param status flags), 30s in-flight polling.
   - `settings-page.component.spec.ts` & `admin-billing-panel.component.spec.ts`: `/config`-driven upgrade navigation, transaction history actions, admin reconciliation dialog.
2. **Playwright E2E (`PAYMENT_PROVIDER=local_mock`)**:
   - `/pricing` -> `/checkout` -> create VietQR order -> switch to MoMo (auto-cancels VietQR order) -> confirm mock payment -> verify `PREMIUM` tier & expiry in `/settings` -> verify Admin revenue summary & manual reconcile in `/admin`.

### 2.2. Runnable Frontend Quality Gates
```bash
cd frontend
npm run api:gen
pnpm exec ng lint
pnpm exec ng test --watch=false
npx ng build --configuration production
npx playwright test
```

---

## 3. Production Go-Live Checklist (Real Gateways)

1. **Configure `.env` (per desired gateway)**:
   - Set `BILLING_RELEASE_MODE=PAID_ENABLED` and `APP_PUBLIC_API_URL=https://<your-api-domain>`.
   - Populate production credentials only for gateways you want active:
     - **VietQR (PayOS)**: `PAYOS_CLIENT_ID`, `PAYOS_API_KEY`, `PAYOS_CHECKSUM_KEY` (`PAYOS_BASE_URL=https://api-merchant.payos.vn`).
     - **MoMo**: `MOMO_PARTNER_CODE`, `MOMO_ACCESS_KEY`, `MOMO_SECRET_KEY` (`MOMO_BASE_URL=https://payment.momo.vn`).
     - **VNPay**: `VNPAY_TMN_CODE`, `VNPAY_HASH_SECRET` (`VNPAY_PAYMENT_URL=https://pay.vnpay.vn/vpcpay.html`).
   - Optionally restrict active channels via `BILLING_ENABLED_METHODS=vietqr,momo,vnpay`.
   - Confirm `PAYMENT_PROVIDER` is **not** `local_mock` (staging/production fails closed otherwise).
2. **Register HTTPS Webhook / IPN URLs on Merchant Portals**:
   - **PayOS**: `https://<your-api-domain>/api/v1/account/billing/webhooks/payos` (verify ping returns `200 {"success": true}`).
   - **MoMo**: `https://<your-api-domain>/api/v1/account/billing/webhooks/momo` (returns `204`).
   - **VNPay**: `https://<your-api-domain>/api/v1/account/billing/webhooks/vnpay` (returns `200 {"RspCode": "00", ...}`).
3. **Live Smoke Verification**:
   - Open `/checkout` and confirm only configured gateways are enabled.
   - Scan VietQR image with a Vietnamese banking app and verify bank account, exact amount, and 25-char ASCII transfer memo.
   - Verify MoMo and VNPay redirect URLs open production checkout pages and return to `/billing/result`, resolving server-verified `PAID` status.
4. **UI, A11y & Security Sign-Off**:
   - Check responsive layout at `375px`, `768px`, and `1024px` in Light and Dark modes.
   - Verify keyboard navigation (`Tab`, `Enter`, `Esc`) and Lighthouse Accessibility >= 90.
   - Inspect backend logs to confirm zero leakage of PayOS/MoMo/VNPay secrets, checksum keys, or signatures.
