# Data Model & Migration Specification: Multi-Gateway Billing & Subscriptions

**Feature ID**: `001-multi-gateway-billing`  
**Alembic Revision**: `0016_multi_gateway_billing_and_subscriptions.py` (`down_revision = "0015_add_notifications_table"`)  
**Table Count Invariant**: **0 new tables** (modifies only existing `users` and `payment_transactions`; uses existing `outbox_events`, `processed_events`, `notifications`, `ai_quotas`, `roadmaps`, `schedule_change_logs`).

---

## 1. Table Changes: `users`

| Column / Index | Change | SQL Type & Constraints | Semantics |
|---|---|---|---|
| `premium_expires_at` | **ADD COLUMN** | `TIMESTAMPTZ NULL` | UTC expiration timestamp for `PREMIUM` tier. On upgrade/renewal: `MAX(premium_expires_at, now) + INTERVAL '30 days' \| '365 days'` (`BR-PAY-03`). On downgrade to `FREE` (`UC-ACC-10`), timestamp is preserved for audit/history; downgrade selector strictly filters `tier = 'PREMIUM' AND premium_expires_at < NOW()`. |
| `idx_users_premium_expires` | **ADD INDEX** | Partial B-tree on `(tier, premium_expires_at) WHERE tier = 'PREMIUM' AND premium_expires_at IS NOT NULL` | Accelerates daily Taskiq expiry downgrade scan (`UC-ACC-10`). |

---

## 2. Table Changes: `payment_transactions`

### 2.1. Updated Constraints

| Constraint | Action | Definition |
|---|---|---|
| `chk_payment_transactions_provider` | **DROP & RECREATE** | `gateway_provider IN ('PAYOS', 'MOMO', 'VNPAY', 'MOCK')` |
| `chk_payment_transactions_status` | **DROP & RECREATE** | `status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED', 'EXPIRED', 'REFUNDED')` |
| `chk_payment_transactions_method` | **ADD** | `payment_method IN ('VIETQR', 'MOMO', 'VNPAY')` |
| `chk_payment_transactions_plan_code` | **ADD** | `plan_code IN ('PREMIUM_MONTHLY', 'PREMIUM_YEARLY')` |

### 2.2. Added Columns

| Column | Type | Nullable / Default | Purpose |
|---|---|---|---|
| `payment_method` | `VARCHAR(20)` | `NOT NULL DEFAULT 'VIETQR'` | Selected method (`VIETQR`, `MOMO`, `VNPAY`). |
| `plan_code` | `VARCHAR(32)` | `NOT NULL DEFAULT 'PREMIUM_MONTHLY'` | Selected plan (`PREMIUM_MONTHLY`, `PREMIUM_YEARLY`). |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL` | Checkout TTL (`created_at + 15 minutes`). Migration backfills existing rows via `created_at + INTERVAL '15 minutes'` before setting `NOT NULL`. |
| `checkout_url` | `TEXT` | `NULL` | Hosted gateway URL (PayOS `checkoutUrl`, MoMo `payUrl`, VNPay signed redirect URL). |
| `qr_code_data` | `TEXT` | `NULL` | Raw EMVCo QR payload (PayOS `qrCode`) or MoMo `qrCodeUrl`. |
| `provider_order_id` | `VARCHAR(100)` | `NULL` | Gateway-side order identifier (PayOS numeric `orderCode`, MoMo `requestId`, VNPay `vnp_TxnRef`). |
| `provider_txn_id` | `VARCHAR(100)` | `NULL` | Gateway settlement reference (`reference` / `transId` / `vnp_TransactionNo`). |
| `payment_instructions` | `JSONB` | `NULL` | Non-sensitive display metadata (`bank_bin`, `bank_name`, `bank_account_number`, `bank_account_name`, `transfer_content`, `deeplink`). Never stores secrets/signatures. |
| `failure_reason` | `VARCHAR(255)` | `NULL` | Gateway error/cancel code or `DISCREPANCY_HOLD` note. |
| `late_payment_reconciled` | `BOOLEAN` | `NOT NULL DEFAULT FALSE` | Set `TRUE` when settled via `EXPIRED -> PAID` (`BR-PAY-05`). |
| `manual_reconciled` | `BOOLEAN` | `NOT NULL DEFAULT FALSE` | Set `TRUE` when reconciled by Admin (`UC-27`). |
| `bank_ref_code` | `VARCHAR(100)` | `NULL` | Bank statement reference code entered by Admin (`UC-27`). |
| `reconciliation_reason` | `TEXT` | `NULL` | Admin justification note (`UC-27`). |
| `reconciled_by_admin_id` | `UUID` | `NULL`, `REFERENCES users(id) ON DELETE SET NULL` | Admin actor who performed manual reconciliation. |
| `reconciled_at` | `TIMESTAMPTZ` | `NULL` | UTC timestamp of manual reconciliation. |

### 2.3. Added Indexes

| Index | Definition | Purpose |
|---|---|---|
| `uq_payment_transactions_provider_order` | `UNIQUE` partial index on `(gateway_provider, provider_order_id) WHERE provider_order_id IS NOT NULL` | Prevents duplicate gateway order IDs and supports fast `FOR UPDATE` webhook lookup by `(provider, provider_order_id)`. |
| `idx_payment_transactions_pending_expires` | Partial B-tree index on `(expires_at) WHERE status = 'PENDING'` | Accelerates 5-minute expiry sweeper (`UC-ACC-08`) with `FOR UPDATE SKIP LOCKED`. |

### 2.4. Downgrade & Schema Sync Contract
- `0016` implements complete `upgrade()` and reversible `downgrade()` dropping the new indexes, columns, and restoring prior CHECK constraints.
- After running `alembic upgrade head`, run `bash scripts/dump_schema.sh` so `docs/database/schema.sql` matches PostgreSQL with zero drift.

---

## 3. Pure Domain Policy Rules (`account/domain/services/payment_policy.py`)

All functions are pure Python (explicit `now: datetime`, zero I/O):

1. **`compute_extended_premium_expiry(current_expires_at, plan_code, now) -> datetime`**:
   - Duration: `PREMIUM_MONTHLY -> 30 days`, `PREMIUM_YEARLY -> 365 days`.
   - Base timestamp: `max(current_expires_at, now)` if `current_expires_at is not None` else `now`.
   - Returns `base + timedelta(days=duration_days)`.
2. **`validate_settlement_transition(current_status, *, allow_late_expired, manual_reconcile) -> tuple[bool, bool]`**:
   - Returns `(is_already_paid, is_late_reconciled)`:
     - `PAID` -> `(True, False)` (idempotent no-op).
     - `PENDING` -> `(False, False)`.
     - `EXPIRED` with `allow_late_expired=True` or `manual_reconcile=True` -> `(False, not manual_reconcile)`.
     - `FAILED` / `CANCELLED` / `REFUNDED` -> raises `InvalidPaymentStateTransitionError`.
3. **`validate_payment_amount(expected_vnd, actual_vnd, currency) -> None`**:
   - Enforces `currency == "VND"` and `actual_vnd == expected_vnd`; otherwise raises `PaymentAmountMismatchError`.

---

## 4. Cross-Context Outbox Events & Consumers

Written to `outbox_events` in the same `AsyncUnitOfWork` as the triggering `account` mutation; consumers enforce idempotency via `processed_events`.

### 4.1. `UserUpgradedToPremiumEvent` (`account/public_api.py`)
- **Fields**: `user_id: UUID`, `plan_code: str`, `premium_expires_at: datetime`, `transaction_id: UUID` (plus base `DomainEvent` metadata).
- **Producers**: `SettlePaymentTransactionUseCase`, `AdminReconcilePaymentUseCase`.
- **Consumer (`account`)**: Notification handler creates a confirmation entry in `notifications`.

### 4.2. `UserDowngradedToFreeEvent` (`account/public_api.py`)
- **Fields**: `user_id: UUID`, `expired_at: datetime`, `max_active_roadmaps: int = 3`.
- **Producer**: `DowngradeExpiredPremiumUsersUseCase` (`UC-ACC-10`, daily `00:10 UTC`).
- **Consumer 1 (`planning`)**: `HandleUserDowngradedToFreeEventUseCase` (`CONSUMER_NAME = "planning.user_downgraded_edf_consumer"`):
  1. Checks `outbox_repo.is_event_processed(event_id, CONSUMER_NAME)`.
  2. Locks all `ACTIVE` roadmaps for `user_id` (`for_update=True`).
  3. Maps `RoadmapORM.last_study_activity_at` onto `Roadmap` domain entity.
  4. Sorts by EDF: `target_date ASC NULLS LAST`, tie-break `last_study_activity_at DESC NULLS LAST`, `created_at DESC`.
  5. Keeps top `max_active_roadmaps` (3) `ACTIVE`; calls `roadmap.pause(now)` on excess roadmaps **without incrementing `reschedule_count`** (`BUSR-07`).
  6. Appends `schedule_change_logs` with `trigger_type = "TIER_DOWNGRADE_EDF"` and calls `mark_event_processed` in the same `AsyncUnitOfWork`.
- **Consumer 2 (`account`)**: Notification handler inserts an expiration & downgrade notice into `notifications`.
