from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.account.application.ports.payment_ports import (
    AdminBillingSummaryRecordDTO,
    AdminPaymentTransactionRowDTO,
    PaymentTransactionRepositoryPort,
)
from src.account.domain.models.payment_transaction import PaymentTransaction
from src.account.infrastructure.orm.user_orm import PaymentTransactionORM, UserORM

_IMMUTABLE_FIELDS: tuple[str, ...] = (
    "id",
    "user_id",
    "transaction_ref",
    "gateway_provider",
    "payment_method",
    "plan_code",
    "plan_snapshot",
    "amount_vnd",
    "currency",
    "expires_at",
    "checkout_url",
    "qr_code_url",
    "qr_code_data",
    "provider_order_id",
    "payment_instructions",
    "created_at",
)
_MUTABLE_FIELDS: tuple[str, ...] = (
    "status",
    "paid_at",
    "webhook_signature_verified",
    "provider_txn_id",
    "failure_reason",
    "late_payment_reconciled",
    "manual_reconciled",
    "bank_ref_code",
    "reconciliation_reason",
    "reconciled_by_admin_id",
    "reconciled_at",
    "updated_at",
)


def _to_domain(row: PaymentTransactionORM) -> PaymentTransaction:
    return PaymentTransaction(
        id=row.id,
        user_id=row.user_id,
        transaction_ref=row.transaction_ref,
        gateway_provider=row.gateway_provider,
        amount_vnd=row.amount_vnd,
        currency=row.currency,
        status=row.status,
        qr_code_url=row.qr_code_url,
        webhook_signature_verified=row.webhook_signature_verified,
        paid_at=row.paid_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
        payment_method=row.payment_method,
        plan_code=row.plan_code,
        plan_snapshot=row.plan_snapshot,
        expires_at=row.expires_at,
        checkout_url=row.checkout_url,
        qr_code_data=row.qr_code_data,
        provider_order_id=row.provider_order_id,
        provider_txn_id=row.provider_txn_id,
        payment_instructions=dict(row.payment_instructions)
        if isinstance(row.payment_instructions, dict)
        else None,
        failure_reason=row.failure_reason,
        late_payment_reconciled=row.late_payment_reconciled,
        manual_reconciled=row.manual_reconciled,
        bank_ref_code=row.bank_ref_code,
        reconciliation_reason=row.reconciliation_reason,
        reconciled_by_admin_id=row.reconciled_by_admin_id,
        reconciled_at=row.reconciled_at,
    )


class SqlAlchemyPaymentTransactionRepository(PaymentTransactionRepositoryPort):
    """SQLAlchemy 2.0 Async Repository for `payment_transactions`.

    Only performs add/flush; transactions are committed by AsyncUnitOfWork.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_recent_pending(
        self,
        *,
        user_id: UUID,
        amount_vnd: int,
        since: datetime,
    ) -> PaymentTransaction | None:
        stmt = (
            select(PaymentTransactionORM)
            .where(
                PaymentTransactionORM.user_id == user_id,
                PaymentTransactionORM.amount_vnd == amount_vnd,
                PaymentTransactionORM.status == "PENDING",
                PaymentTransactionORM.created_at >= since,
            )
            .order_by(PaymentTransactionORM.created_at.desc())
            .limit(1)
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_domain(row) if row is not None else None

    async def find_active_pending_for_user_for_update(
        self,
        user_id: UUID,
    ) -> list[PaymentTransaction]:
        stmt = (
            select(PaymentTransactionORM)
            .where(
                PaymentTransactionORM.user_id == user_id,
                PaymentTransactionORM.status == "PENDING",
            )
            .order_by(PaymentTransactionORM.created_at.desc())
            .with_for_update()
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_domain(r) for r in rows]

    async def has_pending_for_user(self, user_id: UUID) -> bool:
        stmt = (
            select(PaymentTransactionORM.id)
            .where(
                PaymentTransactionORM.user_id == user_id,
                PaymentTransactionORM.status == "PENDING",
            )
            .limit(1)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none() is not None

    async def find_by_id(self, transaction_id: UUID) -> PaymentTransaction | None:
        stmt = select(PaymentTransactionORM).where(PaymentTransactionORM.id == transaction_id)
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_domain(row) if row is not None else None

    async def find_by_id_for_update(self, transaction_id: UUID) -> PaymentTransaction | None:
        stmt = (
            select(PaymentTransactionORM)
            .where(PaymentTransactionORM.id == transaction_id)
            .with_for_update()
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_domain(row) if row is not None else None

    async def find_by_ref(self, transaction_ref: str) -> PaymentTransaction | None:
        stmt = select(PaymentTransactionORM).where(
            PaymentTransactionORM.transaction_ref == transaction_ref
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_domain(row) if row is not None else None

    async def find_by_ref_for_update(self, transaction_ref: str) -> PaymentTransaction | None:
        stmt = (
            select(PaymentTransactionORM)
            .where(PaymentTransactionORM.transaction_ref == transaction_ref)
            .with_for_update()
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_domain(row) if row is not None else None

    async def find_by_provider_order_id_for_update(
        self,
        *,
        gateway_provider: str,
        provider_order_id: str,
    ) -> PaymentTransaction | None:
        stmt = (
            select(PaymentTransactionORM)
            .where(
                PaymentTransactionORM.gateway_provider == gateway_provider,
                PaymentTransactionORM.provider_order_id == provider_order_id,
            )
            .with_for_update()
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_domain(row) if row is not None else None

    async def list_for_user(
        self,
        user_id: UUID,
        *,
        limit: int = 50,
    ) -> list[PaymentTransaction]:
        stmt = (
            select(PaymentTransactionORM)
            .where(PaymentTransactionORM.user_id == user_id)
            .order_by(PaymentTransactionORM.created_at.desc(), PaymentTransactionORM.id.desc())
            .limit(max(1, min(limit, 100)))
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_domain(r) for r in rows]

    async def add(self, transaction: PaymentTransaction) -> None:
        self._session.add(
            PaymentTransactionORM(
                **{name: getattr(transaction, name) for name in _IMMUTABLE_FIELDS + _MUTABLE_FIELDS}
            )
        )
        await self._session.flush()

    async def save(self, transaction: PaymentTransaction) -> None:
        """Persist what the aggregate may change; order terms stay as they were created."""
        row = await self._session.get(PaymentTransactionORM, transaction.id)
        if row is None:
            raise LookupError("payment transaction not found")
        for name in _MUTABLE_FIELDS:
            setattr(row, name, getattr(transaction, name))
        await self._session.flush()

    async def list_overdue_pending_for_update(
        self,
        *,
        now: datetime,
        limit: int = 100,
    ) -> list[PaymentTransaction]:
        """Lock overdue PENDING transactions using FOR UPDATE SKIP LOCKED (UC-ACC-08)."""
        stmt = (
            select(PaymentTransactionORM)
            .where(
                PaymentTransactionORM.status == "PENDING",
                PaymentTransactionORM.expires_at < now,
            )
            .order_by(PaymentTransactionORM.expires_at.asc())
            .limit(max(1, min(limit, 500)))
            .with_for_update(skip_locked=True)
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_domain(row) for row in rows]

    @staticmethod
    def _build_admin_filters(
        *,
        status: str | None = None,
        payment_method: str | None = None,
        search: str | None = None,
        created_from: datetime | None = None,
        created_to: datetime | None = None,
    ) -> list[Any]:
        filters: list[Any] = []
        if status and status.strip().upper() != "ALL":
            filters.append(PaymentTransactionORM.status == status.strip().upper())
        if payment_method and payment_method.strip().upper() != "ALL":
            filters.append(PaymentTransactionORM.payment_method == payment_method.strip().upper())
        if created_from is not None:
            filters.append(PaymentTransactionORM.created_at >= created_from)
        if created_to is not None:
            filters.append(PaymentTransactionORM.created_at < created_to)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    PaymentTransactionORM.transaction_ref.ilike(pattern),
                    PaymentTransactionORM.provider_order_id.ilike(pattern),
                    PaymentTransactionORM.provider_txn_id.ilike(pattern),
                    PaymentTransactionORM.bank_ref_code.ilike(pattern),
                    UserORM.email.ilike(pattern),
                    UserORM.full_name.ilike(pattern),
                )
            )
        return filters

    async def list_all_for_admin(
        self,
        *,
        status: str | None = None,
        payment_method: str | None = None,
        search: str | None = None,
        created_from: datetime | None = None,
        created_to: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AdminPaymentTransactionRowDTO], int]:
        """Query paginated transactions joined with UserORM (same Account context) for Admin UC-27."""
        filters = self._build_admin_filters(
            status=status,
            payment_method=payment_method,
            search=search,
            created_from=created_from,
            created_to=created_to,
        )

        count_stmt = (
            select(func.count(PaymentTransactionORM.id))
            .select_from(PaymentTransactionORM)
            .join(UserORM, UserORM.id == PaymentTransactionORM.user_id)
        )
        if filters:
            count_stmt = count_stmt.where(*filters)
        total = int((await self._session.execute(count_stmt)).scalar_one() or 0)

        safe_limit = max(1, min(limit, 100))
        safe_offset = max(0, offset)
        rows_stmt = (
            select(PaymentTransactionORM, UserORM.email, UserORM.full_name)
            .join(UserORM, UserORM.id == PaymentTransactionORM.user_id)
            .order_by(PaymentTransactionORM.created_at.desc(), PaymentTransactionORM.id.desc())
            .limit(safe_limit)
            .offset(safe_offset)
        )
        if filters:
            rows_stmt = rows_stmt.where(*filters)

        result = (await self._session.execute(rows_stmt)).all()
        items = [
            AdminPaymentTransactionRowDTO(
                transaction=_to_domain(tx_row),
                user_email=email,
                user_full_name=full_name,
            )
            for tx_row, email, full_name in result
        ]
        return items, total

    async def get_admin_billing_summary(
        self,
        *,
        status: str | None = None,
        payment_method: str | None = None,
        search: str | None = None,
        created_from: datetime | None = None,
        created_to: datetime | None = None,
    ) -> AdminBillingSummaryRecordDTO:
        """Compute aggregate billing KPIs respecting active admin filters."""
        filters = self._build_admin_filters(
            status=status,
            payment_method=payment_method,
            search=search,
            created_from=created_from,
            created_to=created_to,
        )
        stmt = (
            select(
                func.coalesce(
                    func.sum(
                        case(
                            (
                                PaymentTransactionORM.status == "PAID",
                                PaymentTransactionORM.amount_vnd,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(case((PaymentTransactionORM.status == "PAID", 1), else_=0)), 0
                ),
                func.coalesce(
                    func.sum(case((PaymentTransactionORM.status == "PENDING", 1), else_=0)), 0
                ),
                func.coalesce(
                    func.sum(case((PaymentTransactionORM.status == "EXPIRED", 1), else_=0)), 0
                ),
                func.coalesce(
                    func.sum(case((PaymentTransactionORM.status == "FAILED", 1), else_=0)), 0
                ),
                func.coalesce(
                    func.sum(case((PaymentTransactionORM.status == "CANCELLED", 1), else_=0)), 0
                ),
                func.coalesce(
                    func.sum(
                        case((PaymentTransactionORM.late_payment_reconciled.is_(True), 1), else_=0)
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(case((PaymentTransactionORM.manual_reconciled.is_(True), 1), else_=0)),
                    0,
                ),
            )
            .select_from(PaymentTransactionORM)
            .join(UserORM, UserORM.id == PaymentTransactionORM.user_id)
        )
        if filters:
            stmt = stmt.where(*filters)
        row = (await self._session.execute(stmt)).one()
        return AdminBillingSummaryRecordDTO(
            total_paid_vnd=int(row[0] or 0),
            paid_count=int(row[1] or 0),
            pending_count=int(row[2] or 0),
            expired_count=int(row[3] or 0),
            failed_count=int(row[4] or 0),
            cancelled_count=int(row[5] or 0),
            late_reconciled_count=int(row[6] or 0),
            manual_reconciled_count=int(row[7] or 0),
        )
