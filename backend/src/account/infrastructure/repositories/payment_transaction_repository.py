from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.account.application.ports.payment_ports import (
    AdminBillingSummaryRecordDTO,
    AdminPaymentTransactionRowDTO,
    PaymentTransactionRecordDTO,
    PaymentTransactionRepositoryPort,
)
from src.account.infrastructure.orm.user_orm import PaymentTransactionORM, UserORM

_DEFAULT_PENDING_TTL = timedelta(minutes=15)


def _to_dto(row: PaymentTransactionORM) -> PaymentTransactionRecordDTO:
    return PaymentTransactionRecordDTO(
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
    ) -> PaymentTransactionRecordDTO | None:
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
        return _to_dto(row) if row is not None else None

    async def find_active_pending_for_user_for_update(
        self,
        user_id: UUID,
    ) -> list[PaymentTransactionRecordDTO]:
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
        return [_to_dto(r) for r in rows]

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

    async def find_by_id(self, transaction_id: UUID) -> PaymentTransactionRecordDTO | None:
        stmt = select(PaymentTransactionORM).where(PaymentTransactionORM.id == transaction_id)
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_dto(row) if row is not None else None

    async def find_by_id_for_update(
        self, transaction_id: UUID
    ) -> PaymentTransactionRecordDTO | None:
        stmt = (
            select(PaymentTransactionORM)
            .where(PaymentTransactionORM.id == transaction_id)
            .with_for_update()
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_dto(row) if row is not None else None

    async def find_by_ref(self, transaction_ref: str) -> PaymentTransactionRecordDTO | None:
        stmt = select(PaymentTransactionORM).where(
            PaymentTransactionORM.transaction_ref == transaction_ref
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_dto(row) if row is not None else None

    async def find_by_ref_for_update(
        self, transaction_ref: str
    ) -> PaymentTransactionRecordDTO | None:
        stmt = (
            select(PaymentTransactionORM)
            .where(PaymentTransactionORM.transaction_ref == transaction_ref)
            .with_for_update()
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_dto(row) if row is not None else None

    async def find_by_provider_order_id_for_update(
        self,
        *,
        gateway_provider: str,
        provider_order_id: str,
    ) -> PaymentTransactionRecordDTO | None:
        stmt = (
            select(PaymentTransactionORM)
            .where(
                PaymentTransactionORM.gateway_provider == gateway_provider,
                PaymentTransactionORM.provider_order_id == provider_order_id,
            )
            .with_for_update()
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        return _to_dto(row) if row is not None else None

    async def list_for_user(
        self,
        user_id: UUID,
        *,
        limit: int = 50,
    ) -> list[PaymentTransactionRecordDTO]:
        stmt = (
            select(PaymentTransactionORM)
            .where(PaymentTransactionORM.user_id == user_id)
            .order_by(PaymentTransactionORM.created_at.desc(), PaymentTransactionORM.id.desc())
            .limit(max(1, min(limit, 100)))
        )
        rows = (await self._session.execute(stmt)).scalars().all()
        return [_to_dto(r) for r in rows]

    async def create_pending(
        self,
        *,
        transaction_id: UUID,
        user_id: UUID,
        transaction_ref: str,
        gateway_provider: str,
        amount_vnd: int,
        qr_code_url: str | None,
        now: datetime,
        payment_method: str = "VIETQR",
        plan_code: str = "PREMIUM_MONTHLY",
        expires_at: datetime | None = None,
        checkout_url: str | None = None,
        qr_code_data: str | None = None,
        provider_order_id: str | None = None,
        payment_instructions: dict[str, Any] | None = None,
        plan_snapshot: dict[str, Any] | None = None,
    ) -> PaymentTransactionRecordDTO:
        orm_obj = PaymentTransactionORM(
            id=transaction_id,
            user_id=user_id,
            transaction_ref=transaction_ref,
            gateway_provider=gateway_provider,
            payment_method=payment_method,
            plan_code=plan_code,
            plan_snapshot=plan_snapshot,
            amount_vnd=amount_vnd,
            currency="VND",
            status="PENDING",
            expires_at=expires_at or (now + _DEFAULT_PENDING_TTL),
            checkout_url=checkout_url,
            qr_code_url=qr_code_url,
            qr_code_data=qr_code_data,
            provider_order_id=provider_order_id,
            payment_instructions=payment_instructions,
            webhook_signature_verified=False,
            late_payment_reconciled=False,
            manual_reconciled=False,
            paid_at=None,
            created_at=now,
            updated_at=now,
        )
        self._session.add(orm_obj)
        await self._session.flush()
        return _to_dto(orm_obj)

    async def mark_paid(
        self,
        transaction_id: UUID,
        *,
        paid_at: datetime,
        webhook_signature_verified: bool,
        provider_txn_id: str | None = None,
        allow_expired: bool = False,
        allow_terminal_recovery: bool = False,
        late_payment_reconciled: bool = False,
        manual_reconciled: bool = False,
        bank_ref_code: str | None = None,
        reconciliation_reason: str | None = None,
        reconciled_by_admin_id: UUID | None = None,
        reconciled_at: datetime | None = None,
    ) -> PaymentTransactionRecordDTO | None:
        stmt = (
            select(PaymentTransactionORM)
            .where(PaymentTransactionORM.id == transaction_id)
            .with_for_update()
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        allowed_statuses: set[str] = {"PENDING"}
        if allow_expired:
            allowed_statuses.add("EXPIRED")
        if allow_terminal_recovery:
            allowed_statuses.update({"CANCELLED", "FAILED"})
        if row is None or row.status not in allowed_statuses:
            return None

        row.status = "PAID"
        row.paid_at = paid_at
        row.webhook_signature_verified = webhook_signature_verified
        if provider_txn_id:
            row.provider_txn_id = provider_txn_id
        row.late_payment_reconciled = late_payment_reconciled
        row.manual_reconciled = manual_reconciled
        if bank_ref_code is not None:
            row.bank_ref_code = bank_ref_code
        if reconciliation_reason is not None:
            row.reconciliation_reason = reconciliation_reason
        if reconciled_by_admin_id is not None:
            row.reconciled_by_admin_id = reconciled_by_admin_id
        if reconciled_at is not None:
            row.reconciled_at = reconciled_at
        row.updated_at = paid_at
        await self._session.flush()
        await self._session.refresh(row)
        return _to_dto(row)

    async def mark_cancelled(
        self,
        transaction_id: UUID,
        *,
        reason: str | None = None,
        now: datetime,
    ) -> PaymentTransactionRecordDTO | None:
        stmt = (
            select(PaymentTransactionORM)
            .where(PaymentTransactionORM.id == transaction_id)
            .with_for_update()
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        if row is None or row.status != "PENDING":
            return None

        row.status = "CANCELLED"
        if reason:
            row.failure_reason = reason[:255]
        row.updated_at = now
        await self._session.flush()
        await self._session.refresh(row)
        return _to_dto(row)

    async def mark_failed(
        self,
        transaction_id: UUID,
        *,
        failure_reason: str | None = None,
        provider_txn_id: str | None = None,
        now: datetime,
    ) -> PaymentTransactionRecordDTO | None:
        stmt = (
            select(PaymentTransactionORM)
            .where(PaymentTransactionORM.id == transaction_id)
            .with_for_update()
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        if row is None or row.status != "PENDING":
            return None

        row.status = "FAILED"
        if failure_reason:
            row.failure_reason = failure_reason[:255]
        if provider_txn_id:
            row.provider_txn_id = provider_txn_id
        row.updated_at = now
        await self._session.flush()
        await self._session.refresh(row)
        return _to_dto(row)

    async def mark_expired(
        self,
        transaction_id: UUID,
        *,
        now: datetime,
    ) -> PaymentTransactionRecordDTO | None:
        stmt = (
            select(PaymentTransactionORM)
            .where(PaymentTransactionORM.id == transaction_id)
            .with_for_update()
        )
        row = (await self._session.execute(stmt)).scalar_one_or_none()
        if row is None or row.status != "PENDING":
            return None

        row.status = "EXPIRED"
        row.updated_at = now
        await self._session.flush()
        await self._session.refresh(row)
        return _to_dto(row)

    async def expire_overdue_pending_batch(
        self,
        *,
        now: datetime,
        limit: int = 100,
    ) -> list[PaymentTransactionRecordDTO]:
        """Expire overdue PENDING transactions using FOR UPDATE SKIP LOCKED (UC-ACC-08)."""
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
        expired: list[PaymentTransactionRecordDTO] = []
        for row in rows:
            row.status = "EXPIRED"
            row.updated_at = now
            expired.append(_to_dto(row))
        if rows:
            await self._session.flush()
        return expired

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
                transaction=_to_dto(tx_row),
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
