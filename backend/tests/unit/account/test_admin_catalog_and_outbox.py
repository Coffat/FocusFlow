from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from src.account.application.use_cases.admin_outbox import AdminInspectOutboxUseCase
from src.account.application.use_cases.admin_plans import (
    AdminUpdateBillingCatalogUseCase,
    BillingCatalogConflictError,
    UpdateBillingCatalogRequest,
    default_catalog,
)
from src.account.domain.exceptions.admin_users import AdminUserForbiddenError
from src.account.domain.services.payment_policy import compute_extended_premium_expiry
from src.planning.domain.exceptions import ActiveRoadmapLimitExceededError
from src.planning.domain.models.roadmap import Roadmap


def make_uow() -> MagicMock:
    uow = MagicMock()
    uow.__aenter__ = AsyncMock(return_value=uow)
    uow.__aexit__ = AsyncMock(return_value=False)
    uow.commit = AsyncMock()
    return uow


@pytest.mark.asyncio
async def test_catalog_optimistic_version_and_admin_guard() -> None:
    catalog = default_catalog()
    request = UpdateBillingCatalogRequest(expected_version=0, plans=catalog.plans)
    repo = AsyncMock()
    repo.current.return_value = catalog
    uow = make_uow()
    uc = AdminUpdateBillingCatalogUseCase(repo, uow)
    admin_id = uuid4()
    with pytest.raises(AdminUserForbiddenError):
        await uc.execute(admin_id=admin_id, role="LEARNER", request=request)
    repo.lock.assert_not_awaited()
    saved = await uc.execute(admin_id=admin_id, role="ADMIN", request=request)
    assert saved.version == 1 and saved.updated_by == admin_id
    uow.commit.assert_awaited_once()
    repo.current.return_value = saved
    with pytest.raises(BillingCatalogConflictError):
        await uc.execute(admin_id=admin_id, role="ADMIN", request=request)
    assert repo.append.await_count == 1


@pytest.mark.parametrize(
    "field,value",
    [("amount_vnd", 0), ("duration_days", 0), ("ai_monthly_limit", -1), ("max_active_roadmaps", 0)],
)
def test_reject_invalid_catalog(field: str, value: int) -> None:
    plans = [p.model_dump() for p in default_catalog().plans]
    plans[0][field] = value
    with pytest.raises(ValidationError):
        UpdateBillingCatalogRequest(expected_version=0, plans=plans)


def test_purchased_duration_and_roadmap_entitlement_are_enforced() -> None:
    now = datetime(2026, 12, 19, tzinfo=UTC)
    assert compute_extended_premium_expiry(
        now + timedelta(days=2), "PREMIUM_MONTHLY", now, duration_days=45
    ) == now + timedelta(days=47)
    Roadmap.validate_active_limit(tier="PREMIUM", current_active_count=19, max_active_roadmaps=20)
    with pytest.raises(ActiveRoadmapLimitExceededError):
        Roadmap.validate_active_limit(tier="PREMIUM", current_active_count=5, max_active_roadmaps=5)


@pytest.mark.asyncio
async def test_outbox_acknowledgement_is_separate_from_delivery_and_guarded() -> None:
    repo = AsyncMock()
    uow = make_uow()
    uc = AdminInspectOutboxUseCase(repo, uow)
    admin_id, event_id = uuid4(), uuid4()
    with pytest.raises(AdminUserForbiddenError):
        await uc.acknowledge(admin_id=admin_id, role="LEARNER", event_ids=[event_id])
    repo.acknowledge.assert_not_awaited()
    await uc.acknowledge(admin_id=admin_id, role="ADMIN", event_ids=[event_id])
    repo.acknowledge.assert_awaited_once_with(admin_id, [event_id])
    uow.commit.assert_awaited_once()
