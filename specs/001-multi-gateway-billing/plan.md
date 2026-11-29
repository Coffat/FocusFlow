# Implementation Plan: Multi-Gateway Production Billing & Subscription Lifecycle

**Feature ID**: `001-multi-gateway-billing`  
**Spec**: [spec.md](./spec.md)  
**Supporting Artifacts**: [research.md](./research.md) | [data-model.md](./data-model.md) | [contracts/billing-api.md](./contracts/billing-api.md) | [quickstart.md](./quickstart.md)

---

## 1. Technical Context

| Dimension | Specification |
|---|---|
| **Backend Runtime** | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 async (`asyncpg`), Alembic (`0015_add_notifications_table` -> `0016_multi_gateway_billing_and_subscriptions`), `httpx>=0.28.0`, Taskiq + Redis Streams, PostgreSQL 16 |
| **Frontend Runtime** | Angular 21+ (standalone, zoneless, `OnPush`, Signals), PrimeNG v21, Tailwind CSS v4, `lucide-angular`, `openapi-typescript`, `pnpm` |
| **Bounded Contexts** | Primary owner: `account`. Cross-context consumer: `planning` (via Outbox `UserDowngradedToFreeEvent`). Shared infrastructure: `shared_kernel` (config, CSRF exemptions, log redaction, outbox relay). |
| **New Third-Party Libraries** | **0** Backend libraries (uses stdlib `hmac`/`hashlib`/`urllib.parse` + existing `httpx`). **0** Frontend libraries (VietQR rendered via `https://img.vietqr.io/image/...`; UI uses PrimeNG v21 + Tailwind v4 + Lucide). |
| **Database Table Delta** | **0 new tables** — only `ALTER TABLE` on existing `users` and `payment_transactions` (preserves 35-table SRS target). |
| **Offline / CI Mode** | `PAYMENT_PROVIDER=local_mock` inside `dev`/`test`/`local`; production gateway adapters tested offline via `httpx.MockTransport` and canonical signature test vectors. |

---

## 2. Constitution & Architecture Gate Check (`AGENTS.md` & `import-linter`)

| Gate | Requirement | Compliance Design |
|---|---|---|
| **Context Isolation** | Zero cross-context imports between `account` and `planning` (except `public_api` / `shared_kernel`). | `account` emits `UserDowngradedToFreeEvent` (declared in `account/public_api.py`) to `outbox_events`; `planning` consumes it idempotently via `processed_events`. Zero cross-context ORM `relationship()` or SQL `JOIN`. |
| **Hexagonal Layering** | `presentation -> infrastructure -> application -> domain`. `domain` is pure Python (no I/O, no `datetime.now()`); `application` imports no FastAPI/SQLAlchemy/Taskiq. | `account/domain/services/payment_policy.py` accepts explicit `now: datetime`. `application/` depends only on `PaymentGatewayPort`, `PaymentGatewayRegistryPort`, and repository ports. HTTP/HMAC adapters live in `infrastructure/adapters/`. |
| **Transaction & Outbox Discipline** | `AsyncUnitOfWork` owns commits; repositories only `add`/`flush`; Outbox written in the same ACID transaction. | Settlement, manual reconciliation, and daily downgrade each mutate state and append Outbox events inside one `AsyncUnitOfWork`. |
| **Outbox Relay Safety** | `relay.py` marks unhandled events as `FAILED (NO_HANDLER_REGISTERED)`. | Both `UserUpgradedToPremiumEvent` (`account` notification handler) and `UserDowngradedToFreeEvent` (`planning` EDF handler + `account` notification handler) register handlers before events are emitted. |
| **Security & IDOR** | Cookie JWT (`withCredentials`), IDOR returns `404`, dual-layer Admin RBAC, CSRF exempt only on signed webhook paths, zero secret logging. | All learner endpoints verify `tx.user_id == current_user.id`. Admin endpoints check `get_current_admin_user` AND role `ADMIN` inside use cases. All gateway keys/signatures added to `SENSITIVE_KEYS`. |
| **Frontend Contracts & Standards** | Standalone, `OnPush`, zoneless, Signals, `@if/@for(track)/@switch`, generated types from `schema.d.ts`, no `any`, responsive 375–1024px, dark mode, a11y. | Regenerate `frontend/src/app/core/api/schema.d.ts` via `npm run api:gen` after backend changes; zero hand-written API interfaces. |

---

## 3. Bounded Context & Module Boundaries

```mermaid
flowchart LR
    FE["Angular Frontend\n(/checkout, /billing/result, /settings, /admin)"] -->|HTTP + Cookie JWT| ACC_PRES["account/presentation\n(billing_router, admin_billing_router, tasks)"]
    GW["PayOS / MoMo / VNPay\nProduction Gateways"] -->|Signed Webhook / IPN| ACC_PRES
    ACC_PRES --> ACC_APP["account/application\n(use_cases, ports, dtos)"]
    ACC_APP --> ACC_DOM["account/domain\n(payment_policy, exceptions)"]
    ACC_APP --> ACC_INFRA["account/infrastructure\n(PayOS/MoMo/VNPay/Mock adapters, repos, ORM)"]
    ACC_INFRA -->|Async httpx + HMAC| GW
    ACC_INFRA -->|ACID UoW + outbox_events| PG[(PostgreSQL 16)]
    PG -->|Outbox Relay| ACC_NOTIF["account notification handlers\n(Upgraded / Downgraded)"]
    PG -->|Outbox Relay + processed_events| PLAN_CONS["planning/application\n(HandleUserDowngradedToFreeEventUseCase)"]
```

---

## 4. File Layout (Planned Changes)

### 4.1. Shared Kernel & Environment Config
- **MODIFY** `backend/src/shared_kernel/config.py` — Production env vars for PayOS, MoMo, VNPay, `APP_PUBLIC_API_URL`, `BILLING_ENABLED_METHODS`, `MethodCapability`, updated `resolve_billing_capabilities`.
- **MODIFY** `backend/src/shared_kernel/infrastructure/security/csrf_middleware.py` — Add `/api/v1/account/billing/webhooks/{payos,momo,vnpay}` to `EXEMPT_WEBHOOK_PATHS`.
- **MODIFY** `backend/src/shared_kernel/logging.py` — Add payment secrets/headers/signature keys to `SENSITIVE_KEYS`.
- **MODIFY** `.env.example` & `.env.prod.example` — Document empty production placeholders for PayOS, MoMo, VNPay, `APP_PUBLIC_API_URL`.

### 4.2. Database Migration & Schema Sync
- **NEW** `backend/alembic/versions/0016_multi_gateway_billing_and_subscriptions.py` (`down_revision = "0015_add_notifications_table"`).
- **SYNC** `docs/database/schema.sql` via `scripts/dump_schema.sh` after `alembic upgrade head` (never hand-edited).

### 4.3. Backend — `account` Bounded Context
- **Domain**:
  - **MODIFY** `backend/src/account/domain/exceptions/billing.py`
  - **NEW** `backend/src/account/domain/services/payment_policy.py`
  - **MODIFY** `backend/src/account/public_api.py` (extend `UserUpgradedToPremiumEvent`, add `UserDowngradedToFreeEvent`)
- **Application**:
  - **MODIFY** `backend/src/account/application/dtos/billing.py`
  - **MODIFY** `backend/src/account/application/ports/payment_ports.py` (async `PaymentGatewayPort`, `PaymentGatewayRegistryPort`, expanded `PaymentTransactionRepositoryPort`)
  - **MODIFY** `backend/src/account/application/use_cases/billing.py` (`CreateBillingCheckoutUseCase`, `GetBillingTransactionUseCase`, `CancelBillingTransactionUseCase`, `SettlePaymentTransactionUseCase`, `ExpirePendingPaymentsUseCase`, `ResetMonthlyAIQuotaUseCase`, `DowngradeExpiredPremiumUsersUseCase`, `AdminListBillingTransactionsUseCase`, `AdminReconcilePaymentUseCase`)
  - **MODIFY** `account` delete-account use case (`FR-PROFILE-002` guard against active `PENDING` payment)
- **Infrastructure**:
  - **NEW** `backend/src/account/infrastructure/adapters/payos_payment_adapter.py`
  - **NEW** `backend/src/account/infrastructure/adapters/momo_payment_adapter.py`
  - **NEW** `backend/src/account/infrastructure/adapters/vnpay_payment_adapter.py`
  - **NEW** `backend/src/account/infrastructure/adapters/payment_gateway_registry.py`
  - **MODIFY** `backend/src/account/infrastructure/adapters/payment_provider_adapter.py` (async `LocalMockPaymentAdapter` supporting `VIETQR`/`MOMO`/`VNPAY`)
  - **MODIFY** `backend/src/account/infrastructure/orm/user_orm.py`
  - **MODIFY** `backend/src/account/infrastructure/repositories/payment_transaction_repository.py`
  - **MODIFY** `backend/src/account/infrastructure/repositories/user_repository.py`
- **Presentation**:
  - **MODIFY** `backend/src/account/presentation/billing_router.py`
  - **NEW** `backend/src/account/presentation/admin_billing_router.py` (mounted at `/api/v1/admin/billing` in `main.py`)
  - **MODIFY** `backend/src/account/presentation/deps.py`
  - **MODIFY** `backend/src/account/presentation/tasks.py` (`sweep_expired_pending_payments`, `reset_monthly_ai_quotas`, `downgrade_expired_premium_users`, notification outbox handlers)

### 4.4. Backend — `planning` Bounded Context
- **MODIFY** `backend/src/planning/domain/models/roadmap.py` & `backend/src/planning/infrastructure/repositories/planning_repositories.py` (map `last_study_activity_at` for EDF tie-breaking)
- **NEW** `backend/src/planning/application/use_cases/tier_downgrade_outbox_consumer.py` (`HandleUserDowngradedToFreeEventUseCase`)
- **MODIFY** `backend/src/planning/presentation/tasks.py` (register `UserDowngradedToFreeEvent` handler + fallback polling)

### 4.5. Frontend — Angular 21+
- **SYNC** `frontend/src/app/core/api/schema.d.ts` (generated via `npm run api:gen`)
- **MODIFY** `frontend/src/app/core/constants/api-endpoints.ts` & `frontend/src/app/core/services/billing.service.ts`
- **NEW** `frontend/src/app/features/billing/`:
  - `billing.routes.ts` (`/checkout`, `/billing/result` with `authGuard`)
  - `data/billing-checkout.store.ts` (Signals store, timestamp countdown, 4s auto-polling with `DestroyRef` cleanup)
  - `pages/checkout-page.component.{ts,html}`
  - `pages/billing-result-page.component.{ts,html}`
- **MODIFY** `frontend/src/app/app.routes.ts`, `frontend/src/app/features/pricing/pricing.component.ts`, `frontend/src/app/features/settings/components/settings-page.component.ts`
- **MODIFY** `frontend/src/app/features/admin/components/admin-dashboard-page.component.ts` + **NEW** `admin-billing.service.ts` & `admin-billing-panel.component.ts`

### 4.6. Tests
- **NEW** `backend/tests/unit/account/test_payment_policy.py`
- **NEW** `backend/tests/unit/account/test_gateway_adapters.py`
- **MODIFY** `backend/tests/integration/account/test_billing_integration.py` & `backend/tests/integration/account/test_billing_webhook_security.py`
- **NEW / MODIFY** Vitest specs (`billing-checkout.store.spec.ts`, `checkout-page.component.spec.ts`, `billing-result-page.component.spec.ts`, `settings-page.component.spec.ts`, `admin-billing-panel.component.spec.ts`) and Playwright E2E spec.

---

## 5. Implementation Sequence

1. **Shared Kernel & Migration (`0016`)**: config, CSRF exemptions, log redaction, Alembic upgrade/downgrade, `dump_schema.sh`.
2. **Backend Domain & Application**: `payment_policy.py`, exceptions, DTOs, ports, `account` use cases, `FR-PROFILE-002` guard, `planning` EDF outbox consumer.
3. **Backend Infrastructure & Presentation**: PayOS/MoMo/VNPay/Mock adapters, gateway registry, ORM/repos, routers, deps, Taskiq scheduled tasks & outbox handlers.
4. **Backend Verification**: `alembic upgrade head` + schema diff, `ruff`, `mypy --strict`, `lint-imports`, `pytest -q`.
5. **Frontend Contract & Implementation**: `npm run api:gen`, services/endpoints, `/checkout`, `/billing/result`, `/pricing`, `/settings`, `/admin` billing reconciliation.
6. **Frontend Verification**: `ng lint`, `ng test --watch=false`, `ng build --configuration production`, `playwright test` (`PAYMENT_PROVIDER=local_mock`).
