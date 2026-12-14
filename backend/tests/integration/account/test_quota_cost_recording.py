import uuid
from decimal import Decimal

import pytest
from sqlalchemy import select
from uuid6 import uuid7

from src.account.infrastructure.adapters.quota_facade_adapter import (
    QuotaFacadeAdapter,
)
from src.account.infrastructure.orm.user_orm import (
    AIUsageLogORM,
    UserORM,
)
from src.shared_kernel.infrastructure.database.session import async_session_factory


@pytest.mark.asyncio
async def test_commit_reservation_cost_with_database_session() -> None:
    """Verify DB session integration recording in AIUsageLogORM."""
    user_id = uuid7()
    unique_email = f"cost_test_{uuid.uuid4().hex}@focusflow.vn"
    async with async_session_factory() as session:
        session.add(
            UserORM(
                id=user_id,
                email=unique_email,
                password_hash="argon2id$mockhash",
                full_name="Cost Test Learner",
                timezone="Asia/Ho_Chi_Minh",
                role="LEARNER",
                tier="FREE",
                is_locked=False,
            )
        )
        await session.commit()

    async with async_session_factory() as session:
        facade = QuotaFacadeAdapter(session=session)
        res_id = await facade.reserve_quota(user_id=user_id, operation_type="SCHEDULE_PROPOSAL")
        await session.commit()

        # Commit reservation with Gemini 3.8 Flash
        await facade.commit_reservation(
            reservation_id=res_id,
            prompt_tokens=4000,
            completion_tokens=1500,
            model_name="gemini-3.8-flash",
        )
        await session.commit()

        # Query written AIUsageLogORM
        stmt = (
            select(AIUsageLogORM)
            .where(AIUsageLogORM.user_id == user_id)
            .order_by(AIUsageLogORM.created_at.desc())
        )
        log = (await session.execute(stmt)).scalars().first()
        assert log is not None
        assert log.prompt_tokens == 4000
        assert log.completion_tokens == 1500
        assert log.total_tokens == 5500
        assert log.model_name == "gemini-3.8-flash"
        # Expected: (4000 * 0.75 + 1500 * 3.75) / 1000000 = (3000 + 5625) / 1000000 = 0.008625 USD
        assert log.estimated_cost_usd == Decimal("0.008625")
