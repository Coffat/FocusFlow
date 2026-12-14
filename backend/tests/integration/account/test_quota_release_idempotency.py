from __future__ import annotations

import pytest
from sqlalchemy import delete, select
from uuid6 import uuid7

from src.account.infrastructure.adapters.quota_facade_adapter import QuotaFacadeAdapter
from src.account.infrastructure.orm import UserORM
from src.account.infrastructure.orm.user_orm import AIQuotaORM, AIQuotaReservationORM
from src.shared_kernel.infrastructure.database.session import async_session_factory


@pytest.mark.asyncio
async def test_quota_facade_release_reservation_is_idempotent_on_double_committed_and_missing() -> (
    None
):
    """QuotaFacadeAdapter.release_reservation is safe on double-release, COMMITTED, and missing IDs."""
    user_id = uuid7()
    async with async_session_factory() as session:
        session.add(
            UserORM(
                id=user_id,
                email=f"quota_idem_{user_id.hex[:8]}@focusflow.vn",
                password_hash="argon2id$mockhash",
                full_name="Quota Idem",
                timezone="Asia/Ho_Chi_Minh",
                role="LEARNER",
                tier="FREE",
                is_locked=False,
            )
        )
        await session.commit()

    try:
        async with async_session_factory() as session:
            facade = QuotaFacadeAdapter(session=session)
            res_1 = await facade.reserve_quota(user_id=user_id, operation_type="ROADMAP_GEN")
            await session.commit()

            # Double release does not crash or double-decrement reserved_calls
            await facade.release_reservation(res_1, reason="FIRST")
            await session.commit()
            await facade.release_reservation(res_1, reason="SECOND")
            await session.commit()

            quota = (
                await session.execute(select(AIQuotaORM).where(AIQuotaORM.user_id == user_id))
            ).scalar_one()
            assert quota.reserved_calls == 0

            # Releasing a COMMITTED reservation is a safe no-op
            res_2 = await facade.reserve_quota(user_id=user_id, operation_type="ROADMAP_GEN")
            await facade.commit_reservation(res_2, prompt_tokens=10, completion_tokens=5)
            await facade.release_reservation(res_2, reason="LATE_CANCEL")
            await session.commit()

            res_2_row = (
                await session.execute(
                    select(AIQuotaReservationORM).where(AIQuotaReservationORM.id == res_2)
                )
            ).scalar_one()
            assert res_2_row.status == "COMMITTED"

            # Releasing a non-existent reservation does not raise
            await facade.release_reservation(uuid7(), reason="MISSING")
    finally:
        AIQuotaORM._credit_ledger_by_user.pop(user_id, None)
        async with async_session_factory() as session:
            await session.execute(delete(UserORM).where(UserORM.id == user_id))
            await session.commit()
