from __future__ import annotations

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import ValidationError

from src.account.application.dtos.admin_users import AdminRevealPiiRequestDTO
from src.account.application.dtos.auth import (
    GoogleAuthCommand,
    RegisterRequestSchema,
    RequestRegisterOtpCommand,
    VerifyRegisterOtpCommand,
)
from src.account.application.dtos.profile import (
    AcceptConsentsRequestDTO,
    DeleteAccountRequestDTO,
    UpdatePrivacySettingsRequestDTO,
)
from src.account.application.use_cases.admin_users import (
    AdminGetUserDetailUseCase,
    AdminListUsersUseCase,
    AdminRevealUserPiiUseCase,
)
from src.account.application.use_cases.auth.google_auth_use_case import GoogleAuthUseCase
from src.account.application.use_cases.auth.register_otp_use_case import (
    RequestRegisterOtpUseCase,
    VerifyRegisterOtpUseCase,
)
from src.account.application.use_cases.profile.delete_account_use_case import DeleteAccountUseCase
from src.account.application.use_cases.profile.privacy_use_cases import (
    AcceptConsentsUseCase,
    GetPrivacySettingsUseCase,
    PurgeAiMemoryUseCase,
    RequestDeleteAccountOtpUseCase,
    UpdatePrivacySettingsUseCase,
)
from src.account.domain.exceptions.account_deletion import AccountDeletionInvalidPasswordError
from src.account.domain.exceptions.admin_users import AdminUserInvalidOperationError
from src.account.domain.models.user import CURRENT_PRIVACY_POLICY_VERSION
from src.account.domain.models.user_consent import (
    ConsentPurpose,
    ConsentSource,
    UserConsentRecord,
    hash_ip_address,
    mask_email_for_admin,
    mask_full_name_for_admin,
)
from src.account.domain.services.password_hasher import PasswordHasher
from src.account.public_api import UserSnapshotDTO
from src.evaluation.application.use_cases.account_deleted_consumer import (
    HandleAccountDeletedEvaluationUseCase,
)
from src.execution.application.use_cases.account_deleted_consumer import (
    HandleAccountDeletedExecutionUseCase,
)
from src.planning.application.services.harness_support import (
    load_planning_harness_context_inputs,
)
from src.planning.application.use_cases.account_deleted_outbox_consumer import (
    HandleAccountDeletedEventUseCase,
)
from src.shared_kernel.infrastructure.audit.repository import sanitize_audit_metadata
from src.shared_kernel.infrastructure.workflow.retention import scrub_clarification_mapping


class _FakeUoW:
    def __init__(self) -> None:
        self.committed = False

    async def __aenter__(self) -> _FakeUoW:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def commit(self) -> None:
        self.committed = True

    async def rollback(self) -> None:
        return None


class _FakeConsentRepo:
    def __init__(self) -> None:
        self.records: list[UserConsentRecord] = []

    async def append_consent(
        self,
        *,
        user_id: uuid.UUID,
        purpose: ConsentPurpose | str,
        granted: bool,
        policy_version: str,
        source: ConsentSource | str,
        ip_hash: str | None = None,
        user_agent: str | None = None,
        created_at: datetime | None = None,
    ) -> UserConsentRecord:
        rec = UserConsentRecord(
            id=uuid.uuid4(),
            user_id=user_id,
            purpose=ConsentPurpose(purpose),
            granted=bool(granted),
            policy_version=policy_version,
            source=ConsentSource(source),
            ip_hash=ip_hash,
            user_agent=user_agent,
            created_at=created_at or datetime.now(UTC),
        )
        self.records.append(rec)
        return rec

    async def list_by_user_id(
        self, user_id: uuid.UUID, *, limit: int = 100
    ) -> list[UserConsentRecord]:
        return [r for r in self.records if r.user_id == user_id][:limit]


class _FakeAuditLogRepo:
    def __init__(self) -> None:
        self.entries: list[dict[str, Any]] = []

    async def append(
        self,
        *,
        action: str,
        resource_type: str,
        actor_user_id: uuid.UUID | None = None,
        target_user_id: uuid.UUID | None = None,
        resource_id: str | None = None,
        reason: str | None = None,
        metadata_json: dict[str, Any] | None = None,
        created_at: datetime | None = None,
    ) -> dict[str, Any]:
        entry = {
            "action": action,
            "resource_type": resource_type,
            "actor_user_id": actor_user_id,
            "target_user_id": target_user_id,
            "resource_id": resource_id,
            "reason": reason,
            "metadata_json": sanitize_audit_metadata(metadata_json),
            "created_at": created_at or datetime.now(UTC),
        }
        self.entries.append(entry)
        return entry


class _FakeOutboxRepo:
    def __init__(self) -> None:
        self.events: list[Any] = []
        self.processed: set[tuple[uuid.UUID, str]] = set()

    async def add_events(self, events: list[Any]) -> None:
        self.events.extend(events)

    async def is_event_processed(self, event_id: uuid.UUID, consumer_name: str) -> bool:
        return (event_id, consumer_name) in self.processed

    async def mark_event_processed(self, event_id: uuid.UUID, consumer_name: str) -> None:
        self.processed.add((event_id, consumer_name))


class _FakeUserRepo:
    def __init__(self, user: Any = None) -> None:
        self.user = user
        self.created_user: Any = None
        self.encrypted_tokens: list[str] = []
        self.anonymized_args: dict[str, Any] | None = None

    async def find_by_email(self, email: str) -> Any | None:
        if self.user is not None and self.user.email == email:
            return self.user
        return None

    async def find_by_id(self, user_id: uuid.UUID) -> Any | None:
        if self.user is not None and self.user.id == user_id:
            return self.user
        return None

    async def find_by_id_for_update(self, user_id: uuid.UUID) -> Any | None:
        return await self.find_by_id(user_id)

    async def create_user_with_quota(self, user: Any, quota: Any = None) -> Any:
        now = datetime.now(UTC)
        user.created_at = now
        user.updated_at = now
        self.user = user
        self.created_user = user
        return user

    async def update_privacy_settings(
        self,
        user_id: uuid.UUID,
        *,
        learner_memory_enabled: bool | None = None,
        analytics_consent_enabled: bool | None = None,
        processing_restricted: bool | None = None,
        age_verified_16_plus: bool | None = None,
        privacy_policy_version: str | None = None,
    ) -> Any | None:
        if self.user is None or self.user.id != user_id:
            return None
        if learner_memory_enabled is not None:
            self.user.learner_memory_enabled = learner_memory_enabled
        if analytics_consent_enabled is not None:
            self.user.analytics_consent_enabled = analytics_consent_enabled
        if processing_restricted is not None:
            self.user.processing_restricted = processing_restricted
        if age_verified_16_plus is not None:
            self.user.age_verified_16_plus = age_verified_16_plus
        if privacy_policy_version is not None:
            self.user.privacy_policy_version = privacy_policy_version
        return self.user

    async def get_encrypted_oauth_tokens(self, user_id: uuid.UUID) -> list[str]:
        return list(self.encrypted_tokens)

    async def anonymize_and_purge_user(
        self,
        user_id: uuid.UUID,
        *,
        anonymized_email: str,
        password_hash: str,
        deleted_at: datetime | None = None,
    ) -> None:
        self.anonymized_args = {
            "user_id": user_id,
            "anonymized_email": anonymized_email,
            "password_hash": password_hash,
            "deleted_at": deleted_at,
        }
        if self.user is not None:
            self.user.email = anonymized_email
            self.user.full_name = "Deleted User"
            self.user.deleted_at = deleted_at

    async def list_users_for_admin(
        self,
        *,
        search: str | None,
        tier: str | None,
        is_locked: bool | None,
        limit: int,
        offset: int,
    ) -> tuple[list[tuple[Any, Any | None]], int]:
        if self.user is None:
            return [], 0
        return [(self.user, None)], 1

    async def get_quota_by_user_id(self, user_id: uuid.UUID) -> Any | None:
        return None


class _FakeOtpRepo:
    def __init__(self, otp_code: str = "123456") -> None:
        self.otp_code = otp_code
        self.saved: dict[str, dict[str, Any]] = {}
        self.sent_purpose: str | None = None

    def generate_otp(self) -> str:
        return self.otp_code

    async def get_cooldown_remaining(self, purpose: str, identifier: str) -> int | None:
        return None

    async def save_otp(
        self, purpose: str, identifier: str, otp_code: str, payload: dict[str, Any] | None = None
    ) -> None:
        self.sent_purpose = purpose
        self.saved[f"{purpose}:{identifier}"] = dict(payload or {})

    async def verify_and_consume_otp(
        self, purpose: str, identifier: str, user_otp: str
    ) -> tuple[bool, str, dict[str, Any]]:
        if user_otp != self.otp_code:
            return False, "Mã OTP không chính xác.", {}
        payload = self.saved.pop(f"{purpose}:{identifier}", {})
        return True, "OK", payload


class _FakeEmailService:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str]] = []

    async def send_otp_email(self, to_email: str, otp_code: str, purpose: str) -> None:
        self.sent.append((to_email, otp_code, purpose))


class _FakeTokenProvider:
    def create_access_token(self, **kwargs: Any) -> str:
        return "access-token"

    def create_refresh_token(self) -> str:
        return "refresh-token"

    def hash_token(self, token: str) -> str:
        return f"hash-{token}"


class _FakeRefreshTokenRepo:
    def __init__(self) -> None:
        self.revoked_users: list[str] = []

    async def save_refresh_token(self, **kwargs: Any) -> None:
        return None

    async def revoke_all_for_user(self, user_id: str) -> None:
        self.revoked_users.append(user_id)


class _FakePaymentRepo:
    async def has_pending_for_user(self, user_id: uuid.UUID) -> bool:
        return False


def _make_user(**overrides: Any) -> Any:
    defaults: dict[str, Any] = {
        "id": uuid.uuid4(),
        "email": "nguyen.an@gmail.com",
        "password_hash": PasswordHasher.hash_password("StrongPass1!"),
        "full_name": "Nguyen Van An",
        "timezone": "Asia/Ho_Chi_Minh",
        "role": "LEARNER",
        "tier": "FREE",
        "premium_expires_at": None,
        "is_locked": False,
        "learner_memory_enabled": True,
        "analytics_consent_enabled": False,
        "processing_restricted": False,
        "age_verified_16_plus": True,
        "privacy_policy_version": CURRENT_PRIVACY_POLICY_VERSION,
        "deleted_at": None,
        "created_at": datetime.now(UTC),
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_register_schema_rejects_missing_or_false_consent() -> None:
    with pytest.raises(ValidationError):
        RegisterRequestSchema(
            full_name="Nguyen Van An",
            email="an@example.com",
            password="StrongPassword1!",
            terms_privacy_accepted=False,
            age_confirmed_16_plus=True,
        )
    with pytest.raises(ValidationError):
        RegisterRequestSchema(
            full_name="Nguyen Van An",
            email="an@example.com",
            password="StrongPassword1!",
            terms_privacy_accepted=True,
            age_confirmed_16_plus=False,
        )


async def test_register_otp_persists_consent_proofs_and_user_flags() -> None:
    user_repo = _FakeUserRepo()
    otp_repo = _FakeOtpRepo(otp_code="654321")
    email_svc = _FakeEmailService()
    consent_repo = _FakeConsentRepo()
    uow = _FakeUoW()

    req_uc = RequestRegisterOtpUseCase(
        user_repo=user_repo,  # type: ignore[arg-type]
        otp_repo=otp_repo,  # type: ignore[arg-type]
        email_service=email_svc,  # type: ignore[arg-type]
    )
    with pytest.raises(ValueError, match="Điều khoản"):
        await req_uc.execute(
            RequestRegisterOtpCommand(
                full_name="Nguyen Van An",
                email="an@example.com",
                password="StrongPassword1!",
                terms_privacy_accepted=False,
                age_confirmed_16_plus=True,
            )
        )

    await req_uc.execute(
        RequestRegisterOtpCommand(
            full_name="Nguyen Van An",
            email="an@example.com",
            password="StrongPassword1!",
            terms_privacy_accepted=True,
            age_confirmed_16_plus=True,
            analytics_consent=True,
            policy_version="2026-12-v1",
            ip_hash=hash_ip_address("127.0.0.1"),
            user_agent="pytest-agent",
        )
    )

    verify_uc = VerifyRegisterOtpUseCase(
        user_repo=user_repo,  # type: ignore[arg-type]
        otp_repo=otp_repo,  # type: ignore[arg-type]
        token_provider=_FakeTokenProvider(),  # type: ignore[arg-type]
        refresh_token_repo=_FakeRefreshTokenRepo(),  # type: ignore[arg-type]
        uow=uow,  # type: ignore[arg-type]
        consent_repo=consent_repo,  # type: ignore[arg-type]
    )
    result = await verify_uc.execute(
        VerifyRegisterOtpCommand(email="an@example.com", otp_code="654321")
    )
    assert result.user.requires_consent is False
    assert user_repo.created_user.age_verified_16_plus is True
    assert user_repo.created_user.analytics_consent_enabled is True
    assert user_repo.created_user.privacy_policy_version == "2026-12-v1"
    purposes = {r.purpose for r in consent_repo.records}
    assert purposes == {
        ConsentPurpose.TERMS_AND_PRIVACY,
        ConsentPurpose.AGE_CONFIRMATION_16_PLUS,
        ConsentPurpose.ANALYTICS,
        ConsentPurpose.AI_MEMORY_PERSONALIZATION,
    }
    assert all(r.source == ConsentSource.REGISTER_FORM for r in consent_repo.records)
    assert all(r.ip_hash == hash_ip_address("127.0.0.1") for r in consent_repo.records)


async def test_google_sso_new_user_requires_explicit_consent() -> None:
    user_repo = _FakeUserRepo()

    class _FakeGoogleAuth:
        def verify_id_token(self, token: str) -> dict[str, Any]:
            return {"email": "sso@example.com", "email_verified": True, "name": "SSO Learner"}

        async def verify_access_token(self, token: str) -> dict[str, Any]:
            return {}

    uc = GoogleAuthUseCase(
        user_repo=user_repo,  # type: ignore[arg-type]
        auth_service=_FakeGoogleAuth(),  # type: ignore[arg-type]
        token_provider=_FakeTokenProvider(),  # type: ignore[arg-type]
        refresh_token_repo=_FakeRefreshTokenRepo(),  # type: ignore[arg-type]
        uow=_FakeUoW(),  # type: ignore[arg-type]
    )
    res = await uc.execute(GoogleAuthCommand(id_token="fake-google-token"))
    assert res.user.requires_consent is True
    assert user_repo.created_user.age_verified_16_plus is False
    assert user_repo.created_user.privacy_policy_version is None


async def test_privacy_settings_consent_accept_and_ai_memory_purge() -> None:
    user = _make_user(age_verified_16_plus=False, privacy_policy_version=None)
    user_repo = _FakeUserRepo(user)
    consent_repo = _FakeConsentRepo()
    audit_repo = _FakeAuditLogRepo()
    uow = _FakeUoW()

    get_uc = GetPrivacySettingsUseCase(
        user_repo=user_repo,  # type: ignore[arg-type]
        consent_repo=consent_repo,  # type: ignore[arg-type]
    )
    initial = await get_uc.execute(user_id=user.id)
    assert initial.requires_consent is True

    accept_uc = AcceptConsentsUseCase(
        user_repo=user_repo,  # type: ignore[arg-type]
        consent_repo=consent_repo,  # type: ignore[arg-type]
        uow=uow,  # type: ignore[arg-type]
        audit_log_repo=audit_repo,  # type: ignore[arg-type]
    )
    accepted = await accept_uc.execute(
        user_id=user.id,
        request=AcceptConsentsRequestDTO(
            terms_privacy_accepted=True,
            age_confirmed_16_plus=True,
            analytics_consent=False,
        ),
    )
    assert accepted.requires_consent is False
    assert accepted.age_verified_16_plus is True

    update_uc = UpdatePrivacySettingsUseCase(
        user_repo=user_repo,  # type: ignore[arg-type]
        consent_repo=consent_repo,  # type: ignore[arg-type]
        uow=uow,  # type: ignore[arg-type]
        audit_log_repo=audit_repo,  # type: ignore[arg-type]
    )
    updated = await update_uc.execute(
        user_id=user.id,
        request=UpdatePrivacySettingsRequestDTO(
            learner_memory_enabled=False,
            processing_restricted=True,
        ),
    )
    assert updated.learner_memory_enabled is False
    assert updated.processing_restricted is True

    class _FakeMemRepo:
        async def purge_all_for_user(self, user_id: uuid.UUID) -> tuple[int, int]:
            return 4, 7

    purge_uc = PurgeAiMemoryUseCase(
        learner_memory_repo=_FakeMemRepo(),  # type: ignore[arg-type]
        uow=uow,  # type: ignore[arg-type]
        audit_log_repo=audit_repo,  # type: ignore[arg-type]
    )
    purged = await purge_uc.execute(user_id=user.id)
    assert purged.deleted_memory_items == 4
    assert purged.deleted_concept_masteries == 7
    assert any(e["action"] == "USER_AI_MEMORY_PURGED" for e in audit_repo.entries)


async def test_harness_support_respects_user_memory_opt_out_and_restriction() -> None:
    user_id = uuid.uuid4()
    goal_id = uuid.uuid4()
    calls = 0

    class _FakeMemoryPort:
        async def list_active_memory_items(self, *args: Any, **kwargs: Any) -> list[Any]:
            nonlocal calls
            calls += 1
            return []

        async def list_concept_masteries(self, *args: Any, **kwargs: Any) -> list[Any]:
            nonlocal calls
            calls += 1
            return []

    class _FakeUserQueryPort:
        def __init__(self, memory_enabled: bool, restricted: bool) -> None:
            self.memory_enabled = memory_enabled
            self.restricted = restricted

        async def get_user_by_id(self, uid: uuid.UUID) -> UserSnapshotDTO:
            return UserSnapshotDTO(
                id=uid,
                email="u@example.com",
                full_name="Learner",
                role="LEARNER",
                tier="FREE",
                is_locked=False,
                learner_memory_enabled=self.memory_enabled,
                processing_restricted=self.restricted,
            )

    await load_planning_harness_context_inputs(
        user_id=user_id,
        goal_id=goal_id,
        query_text="python",
        learner_memory_port=_FakeMemoryPort(),  # type: ignore[arg-type]
        user_query_port=_FakeUserQueryPort(False, False),  # type: ignore[arg-type]
    )
    assert calls == 0

    await load_planning_harness_context_inputs(
        user_id=user_id,
        goal_id=goal_id,
        query_text="python",
        learner_memory_port=_FakeMemoryPort(),  # type: ignore[arg-type]
        user_query_port=_FakeUserQueryPort(True, True),  # type: ignore[arg-type]
    )
    assert calls == 0


async def test_delete_account_with_otp_and_google_oauth_revoke_failsafe() -> None:
    user = _make_user()
    user_repo = _FakeUserRepo(user)
    user_repo.encrypted_tokens = ["enc-token-1"]
    otp_repo = _FakeOtpRepo(otp_code="112233")
    email_svc = _FakeEmailService()
    consent_repo = _FakeConsentRepo()
    audit_repo = _FakeAuditLogRepo()
    outbox_repo = _FakeOutboxRepo()
    refresh_repo = _FakeRefreshTokenRepo()
    revoked_tokens: list[str] = []

    req_dto = DeleteAccountRequestDTO(otp_code="112233", confirm_permanent_deletion=True)
    assert req_dto.otp_code == "112233"
    with pytest.raises(ValidationError):
        DeleteAccountRequestDTO(confirm_permanent_deletion=True)

    otp_uc = RequestDeleteAccountOtpUseCase(
        user_repo=user_repo,  # type: ignore[arg-type]
        otp_repo=otp_repo,  # type: ignore[arg-type]
        email_service=email_svc,  # type: ignore[arg-type]
    )
    await otp_uc.execute(user_id=user.id)
    assert otp_repo.sent_purpose == "delete_account"

    class _FailingRevoker:
        async def revoke_token(self, token: str) -> bool:
            revoked_tokens.append(token)
            raise RuntimeError("Google unreachable")

    scrubbed_users: list[uuid.UUID] = []

    async def _scrub_wf(uid: uuid.UUID) -> int:
        scrubbed_users.append(uid)
        return 1

    del_uc = DeleteAccountUseCase(
        user_repo=user_repo,  # type: ignore[arg-type]
        payment_repo=_FakePaymentRepo(),  # type: ignore[arg-type]
        refresh_token_repo=refresh_repo,  # type: ignore[arg-type]
        outbox_repo=outbox_repo,  # type: ignore[arg-type]
        uow=_FakeUoW(),  # type: ignore[arg-type]
        otp_repo=otp_repo,  # type: ignore[arg-type]
        consent_repo=consent_repo,  # type: ignore[arg-type]
        audit_log_repo=audit_repo,  # type: ignore[arg-type]
        oauth_token_revoker=_FailingRevoker(),
        token_decryptor=lambda raw: raw.replace("enc-", "raw-"),
        scrub_workflows=_scrub_wf,
    )
    with pytest.raises(AccountDeletionInvalidPasswordError):
        await del_uc.execute(user_id=user.id, otp_code="000000")

    await del_uc.execute(user_id=user.id, otp_code="112233")
    assert revoked_tokens == ["raw-token-1"]
    assert user_repo.anonymized_args is not None
    assert user_repo.anonymized_args["deleted_at"] is not None
    assert scrubbed_users == [user.id]
    assert len(outbox_repo.events) == 1
    assert all(
        r.source == ConsentSource.ACCOUNT_DELETED and not r.granted for r in consent_repo.records
    )
    assert any(e["action"] == "ACCOUNT_DELETED" for e in audit_repo.entries)


async def test_cross_context_account_deleted_consumers_are_idempotent() -> None:
    event_id = uuid.uuid4()
    user_id = uuid.uuid4()
    outbox_repo = _FakeOutboxRepo()
    uow = _FakeUoW()

    calls: list[str] = []

    class _EmptyRoadmapRepo:
        async def list_by_user_id(self, uid: uuid.UUID) -> list[Any]:
            return []

    class _EmptyGoalRepo:
        async def get_by_id(self, gid: uuid.UUID) -> Any | None:
            return None

    async def _record(name: str, uid: uuid.UUID) -> int:
        calls.append(f"{name}:{uid}")
        return 1

    planning_uc = HandleAccountDeletedEventUseCase(
        goal_repo=_EmptyGoalRepo(),  # type: ignore[arg-type]
        roadmap_repo=_EmptyRoadmapRepo(),  # type: ignore[arg-type]
        outbox_repo=outbox_repo,  # type: ignore[arg-type]
        uow=uow,  # type: ignore[arg-type]
        purge_knowledge_sources=lambda uid: _record("kb", uid),
        scrub_proposals_and_goals=lambda uid: _record("prop", uid),
        scrub_workflows=lambda uid: _record("wf", uid),
    )
    exec_uc = HandleAccountDeletedExecutionUseCase(
        outbox_repo=outbox_repo,  # type: ignore[arg-type]
        uow=uow,  # type: ignore[arg-type]
        purge_user_notes=lambda uid: _record("notes", uid),
    )
    eval_uc = HandleAccountDeletedEvaluationUseCase(
        outbox_repo=outbox_repo,  # type: ignore[arg-type]
        uow=uow,  # type: ignore[arg-type]
        purge_user_evaluation_data=lambda uid: _record("eval", uid),
    )

    await planning_uc.execute(event_id=event_id, user_id=user_id)
    await planning_uc.execute(event_id=event_id, user_id=user_id)
    await exec_uc.execute(event_id=event_id, user_id=user_id)
    await exec_uc.execute(event_id=event_id, user_id=user_id)
    await eval_uc.execute(event_id=event_id, user_id=user_id)
    await eval_uc.execute(event_id=event_id, user_id=user_id)

    assert calls == [
        f"kb:{user_id}",
        f"prop:{user_id}",
        f"wf:{user_id}",
        f"notes:{user_id}",
        f"eval:{user_id}",
    ]


def test_scrub_clarification_mapping_and_audit_metadata_sanitizer() -> None:
    cleaned, changed = scrub_clarification_mapping(
        {
            "stage": "clarify",
            "clarification_answers": ["I want to learn FastAPI"],
            "nested": {"raw_input": "secret note", "keep": 42},
        }
    )
    assert changed is True
    assert cleaned == {"stage": "clarify", "nested": {"keep": 42}}

    meta = sanitize_audit_metadata({"email": "a@b.com", "token": "abc", "count": 5})
    assert meta == {"email": "[REDACTED]", "token": "[REDACTED]", "count": 5}


async def test_admin_pii_masking_and_reveal_with_reason_audit() -> None:
    assert mask_email_for_admin("nguyen.an@gmail.com") == "n***@gmail.com"
    assert mask_full_name_for_admin("Nguyen Van An") == "N*** V*** A***"

    admin_id = uuid.uuid4()
    target = _make_user(email="nguyen.an@gmail.com", full_name="Nguyen Van An")
    user_repo = _FakeUserRepo(target)
    audit_repo = _FakeAuditLogRepo()
    uow = _FakeUoW()

    list_uc = AdminListUsersUseCase(
        user_repo=user_repo,  # type: ignore[arg-type]
        audit_log_repo=audit_repo,  # type: ignore[arg-type]
        uow=uow,  # type: ignore[arg-type]
    )
    listed = await list_uc.execute(acting_user_role="ADMIN", acting_user_id=admin_id)
    assert listed.items[0].email == "n***@gmail.com"
    assert listed.items[0].full_name == "N*** V*** A***"
    assert audit_repo.entries[-1]["action"] == "ADMIN_LIST_USERS"

    detail_uc = AdminGetUserDetailUseCase(user_repo=user_repo)  # type: ignore[arg-type]
    detail = await detail_uc.execute(acting_user_role="ADMIN", target_user_id=target.id)
    assert detail.email == "n***@gmail.com"

    reveal_uc = AdminRevealUserPiiUseCase(
        user_repo=user_repo,  # type: ignore[arg-type]
        audit_log_repo=audit_repo,  # type: ignore[arg-type]
        uow=uow,  # type: ignore[arg-type]
    )
    with pytest.raises(AdminUserInvalidOperationError):
        await reveal_uc.execute(
            acting_user_id=admin_id,
            acting_user_role="ADMIN",
            target_user_id=target.id,
            request=AdminRevealPiiRequestDTO.model_construct(reason="no"),
        )

    revealed = await reveal_uc.execute(
        acting_user_id=admin_id,
        acting_user_role="ADMIN",
        target_user_id=target.id,
        request=AdminRevealPiiRequestDTO(reason="Ho tro khach hang theo ticket #123"),
    )
    assert revealed.email == "nguyen.an@gmail.com"
    assert revealed.full_name == "Nguyen Van An"
    assert audit_repo.entries[-1]["action"] == "ADMIN_REVEAL_USER_PII"
    assert audit_repo.entries[-1]["target_user_id"] == target.id
    assert audit_repo.entries[-1]["reason"] == "Ho tro khach hang theo ticket #123"
