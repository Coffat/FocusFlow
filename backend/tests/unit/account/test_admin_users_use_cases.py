"""Unit tests for Admin user management use cases (UC-26)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest

from src.account.application.dtos.admin_users import (
    AdminChangeTierRequestDTO,
    AdminLockUserRequestDTO,
    AdminUpdateQuotaRequestDTO,
)
from src.account.application.use_cases.admin_users import (
    AdminChangeUserTierUseCase,
    AdminGetUserDetailUseCase,
    AdminListUsersUseCase,
    AdminSetUserLockUseCase,
    AdminUpdateUserQuotaUseCase,
)
from src.account.domain.exceptions.admin_users import (
    AdminUserForbiddenError,
    AdminUserInvalidOperationError,
    AdminUserNotFoundError,
)

NOW = datetime(2026, 12, 3, tzinfo=UTC)


def _user(role: str = "LEARNER", tier: str = "FREE", locked: bool = False) -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid4(),
        email="u@example.com",
        full_name="U",
        role=role,
        tier=tier,
        premium_expires_at=None,
        is_locked=locked,
        created_at=NOW,
    )


class FakeRepo:
    def __init__(self, *users: SimpleNamespace, quota: SimpleNamespace | None = None) -> None:
        self.users = {u.id: u for u in users}
        self.quota = quota
        self.calls: list[tuple[str, object]] = []

    async def find_by_id_for_update(self, uid):  # noqa: ANN001
        return self.users.get(uid)

    async def find_by_id(self, uid):  # noqa: ANN001
        return self.users.get(uid)

    async def get_quota_by_user_id(self, uid):  # noqa: ANN001
        return self.quota

    async def list_users_for_admin(self, **kw):  # noqa: ANN003
        return [(u, self.quota) for u in self.users.values()], len(self.users)

    async def set_user_locked(self, uid, locked):  # noqa: ANN001
        self.calls.append(("lock", locked))
        self.users[uid].is_locked = locked

    async def upgrade_user_to_premium(self, uid, **kw):  # noqa: ANN001, ANN003
        self.calls.append(("upgrade", kw["premium_expires_at"]))
        self.users[uid].tier = "PREMIUM"

    async def downgrade_user_to_free(self, uid, **kw):  # noqa: ANN001, ANN003
        self.calls.append(("downgrade", kw["free_monthly_limit"]))
        self.users[uid].tier = "FREE"

    async def set_user_quota(self, uid, *, monthly_limit, used_calls):  # noqa: ANN001
        self.calls.append(("quota", (monthly_limit, used_calls)))
        self.quota.monthly_limit = monthly_limit
        self.quota.used_calls = used_calls


class FakeUow:
    committed = 0

    async def __aenter__(self):  # noqa: ANN204
        return self

    async def __aexit__(self, *a):  # noqa: ANN002, ANN204
        return False

    async def commit(self) -> None:
        self.committed += 1


class FakeOutbox:
    def __init__(self) -> None:
        self.events: list[object] = []

    async def add_events(self, events):  # noqa: ANN001
        self.events.extend(events)


class FakeTokens:
    def __init__(self) -> None:
        self.revoked: list[str] = []

    async def revoke_all_for_user(self, uid: str) -> None:
        self.revoked.append(uid)


def _run(coro):  # noqa: ANN001, ANN202
    return asyncio.run(coro)


def test_list_requires_admin() -> None:
    uc = AdminListUsersUseCase(user_repo=FakeRepo(_user()))  # type: ignore[arg-type]
    with pytest.raises(AdminUserForbiddenError):
        _run(uc.execute(acting_user_role="LEARNER"))
    assert _run(uc.execute(acting_user_role="ADMIN")).total == 1


def test_lock_revokes_tokens_and_blocks_self_and_admin() -> None:
    admin, target, other_admin = _user("ADMIN"), _user(), _user("ADMIN")
    repo, tokens, uow = FakeRepo(admin, target, other_admin), FakeTokens(), FakeUow()
    uc = AdminSetUserLockUseCase(user_repo=repo, refresh_token_repo=tokens, uow=uow)  # type: ignore[arg-type]
    body = AdminLockUserRequestDTO(is_locked=True, reason="abuse")
    dto = _run(
        uc.execute(
            acting_user_id=admin.id,
            acting_user_role="ADMIN",
            target_user_id=target.id,
            request=body,
        )
    )
    assert dto.is_locked and tokens.revoked == [str(target.id)] and uow.committed == 1
    for forbidden in (admin.id, other_admin.id):
        with pytest.raises(AdminUserForbiddenError):
            _run(
                uc.execute(
                    acting_user_id=admin.id,
                    acting_user_role="ADMIN",
                    target_user_id=forbidden,
                    request=body,
                )
            )
    with pytest.raises(AdminUserNotFoundError):
        _run(
            uc.execute(
                acting_user_id=admin.id,
                acting_user_role="ADMIN",
                target_user_id=uuid4(),
                request=body,
            )
        )


def test_unlock_does_not_revoke() -> None:
    admin, target = _user("ADMIN"), _user(locked=True)
    tokens = FakeTokens()
    uc = AdminSetUserLockUseCase(
        user_repo=FakeRepo(admin, target), refresh_token_repo=tokens, uow=FakeUow()
    )  # type: ignore[arg-type]
    _run(
        uc.execute(
            acting_user_id=admin.id,
            acting_user_role="ADMIN",
            target_user_id=target.id,
            request=AdminLockUserRequestDTO(is_locked=False, reason="appeal ok"),
        )
    )
    assert tokens.revoked == []


def test_tier_downgrade_emits_event_and_upgrade_sets_expiry() -> None:
    admin, target = _user("ADMIN"), _user(tier="PREMIUM")
    repo, outbox = FakeRepo(admin, target), FakeOutbox()
    uc = AdminChangeUserTierUseCase(user_repo=repo, outbox_repo=outbox, uow=FakeUow())  # type: ignore[arg-type]
    _run(
        uc.execute(
            acting_user_id=admin.id,
            acting_user_role="ADMIN",
            target_user_id=target.id,
            request=AdminChangeTierRequestDTO(tier="FREE", reason="refund"),
            now=NOW,
        )
    )
    assert len(outbox.events) == 1 and repo.calls[0][0] == "downgrade"
    _run(
        uc.execute(
            acting_user_id=admin.id,
            acting_user_role="ADMIN",
            target_user_id=target.id,
            request=AdminChangeTierRequestDTO(tier="PREMIUM", duration_days=10, reason="promo"),
            now=NOW,
        )
    )
    assert repo.calls[1][0] == "upgrade" and (repo.calls[1][1] - NOW).days == 10  # type: ignore[operator]
    assert len(outbox.events) == 1


def test_quota_guards() -> None:
    admin, target = _user("ADMIN"), _user()
    quota = SimpleNamespace(monthly_limit=30, used_calls=10, reserved_calls=5)
    repo = FakeRepo(admin, target, quota=quota)
    uc = AdminUpdateUserQuotaUseCase(user_repo=repo, uow=FakeUow())  # type: ignore[arg-type]
    args = {"acting_user_id": admin.id, "acting_user_role": "ADMIN", "target_user_id": target.id}
    with pytest.raises(AdminUserInvalidOperationError):
        _run(uc.execute(**args, request=AdminUpdateQuotaRequestDTO(reason="no-op")))
    with pytest.raises(AdminUserInvalidOperationError):  # 12 < used(10)+reserved(5)
        _run(
            uc.execute(
                **args, request=AdminUpdateQuotaRequestDTO(monthly_limit=12, reason="too low")
            )
        )
    dto = _run(
        uc.execute(
            **args,
            request=AdminUpdateQuotaRequestDTO(
                monthly_limit=12, reset_used_calls=True, reason="reset"
            ),
        )
    )
    assert dto.quota is not None and dto.quota.monthly_limit == 12 and dto.quota.used_calls == 0


class FakeRoadmapCounts:
    def __init__(self, counts: dict[object, int]) -> None:
        self._counts = counts

    async def count_active_roadmaps_by_user(self, user_ids):  # noqa: ANN001
        return {uid: self._counts.get(uid, 0) for uid in user_ids}


def test_get_user_detail_and_mutations_preserve_active_roadmaps() -> None:
    admin, target = _user("ADMIN"), _user()
    quota = SimpleNamespace(monthly_limit=30, used_calls=5, reserved_calls=0)
    repo = FakeRepo(admin, target, quota=quota)
    roadmap_counts = FakeRoadmapCounts({target.id: 4})

    detail_uc = AdminGetUserDetailUseCase(user_repo=repo, roadmap_counts=roadmap_counts)  # type: ignore[arg-type]
    with pytest.raises(AdminUserForbiddenError):
        _run(detail_uc.execute(acting_user_role="LEARNER", target_user_id=target.id))
    with pytest.raises(AdminUserNotFoundError):
        _run(detail_uc.execute(acting_user_role="ADMIN", target_user_id=uuid4()))
    detail = _run(detail_uc.execute(acting_user_role="ADMIN", target_user_id=target.id))
    assert detail.id == target.id
    assert detail.active_roadmaps == 4

    lock_uc = AdminSetUserLockUseCase(
        user_repo=repo,
        refresh_token_repo=FakeTokens(),
        uow=FakeUow(),
        roadmap_counts=roadmap_counts,
    )  # type: ignore[arg-type]
    locked = _run(
        lock_uc.execute(
            acting_user_id=admin.id,
            acting_user_role="ADMIN",
            target_user_id=target.id,
            request=AdminLockUserRequestDTO(is_locked=True, reason="check"),
        )
    )
    assert locked.active_roadmaps == 4

    tier_uc = AdminChangeUserTierUseCase(
        user_repo=repo,
        outbox_repo=FakeOutbox(),
        uow=FakeUow(),
        roadmap_counts=roadmap_counts,
    )  # type: ignore[arg-type]
    upgraded = _run(
        tier_uc.execute(
            acting_user_id=admin.id,
            acting_user_role="ADMIN",
            target_user_id=target.id,
            request=AdminChangeTierRequestDTO(tier="PREMIUM", duration_days=30, reason="promo"),
            now=NOW,
        )
    )
    assert upgraded.active_roadmaps == 4

    quota_uc = AdminUpdateUserQuotaUseCase(
        user_repo=repo,
        uow=FakeUow(),
        roadmap_counts=roadmap_counts,
    )  # type: ignore[arg-type]
    updated_quota = _run(
        quota_uc.execute(
            acting_user_id=admin.id,
            acting_user_role="ADMIN",
            target_user_id=target.id,
            request=AdminUpdateQuotaRequestDTO(monthly_limit=100, reason="boost"),
        )
    )
    assert updated_quota.active_roadmaps == 4
