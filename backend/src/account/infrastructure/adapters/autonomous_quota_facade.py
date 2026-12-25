from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from src.account.infrastructure.adapters.quota_facade_adapter import SqlAlchemyQuotaFacadeAdapter
from src.account.public_api import QuotaFacadePort
from src.shared_kernel.domain.model_pricing import ModelPricingOverride
from src.shared_kernel.infrastructure.database.session import async_session_factory


class AutonomousQuotaFacade(QuotaFacadePort):
    """Runs each QuotaFacadeAdapter call in short-lived autonomous DB transactions.

    Ensures 2-phase quota reservations (RESERVE -> COMMIT | RELEASE) commit immediately
    without holding row locks across external LLM calls and survive multi-phase use cases
    (e.g., GenerateWeeklyReviewUseCase) that close their read session before LLM execution.
    """

    def __init__(self, session_factory: Any = None) -> None:
        self._session_factory = session_factory or async_session_factory

    async def check_quota_available(
        self,
        user_id: UUID,
        min_credits: int = 1,
    ) -> bool:
        async with self._session_factory() as session:
            facade = SqlAlchemyQuotaFacadeAdapter(session)
            available = await facade.check_quota_available(user_id, min_credits=min_credits)
            await session.commit()
            return available

    async def reserve_quota(
        self,
        user_id: UUID,
        operation_type: str = "ROADMAP_GEN",
        cost: int = 1,
        ttl_seconds: int = 120,
    ) -> UUID:
        async with self._session_factory() as session:
            facade = SqlAlchemyQuotaFacadeAdapter(session)
            reservation_id = await facade.reserve_quota(
                user_id,
                operation_type=operation_type,
                cost=cost,
                ttl_seconds=ttl_seconds,
            )
            await session.commit()
            return reservation_id

    async def commit_reservation(
        self,
        reservation_id: UUID,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        model_name: str = "gemini-3.8-flash",
    ) -> None:
        async with self._session_factory() as session:
            facade = SqlAlchemyQuotaFacadeAdapter(session)
            await facade.commit_reservation(
                reservation_id,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                model_name=model_name,
            )
            await session.commit()

    async def release_reservation(
        self,
        reservation_id: UUID,
        reason: str = "RELEASED",
    ) -> None:
        async with self._session_factory() as session:
            facade = SqlAlchemyQuotaFacadeAdapter(session)
            await facade.release_reservation(reservation_id, reason=reason)
            await session.commit()

    async def extend_reservation_ttl(
        self,
        reservation_id: UUID,
        *,
        ttl_seconds: int = 120,
    ) -> bool:
        async with self._session_factory() as session:
            facade = SqlAlchemyQuotaFacadeAdapter(session)
            extended = await facade.extend_reservation_ttl(
                reservation_id,
                ttl_seconds=ttl_seconds,
            )
            await session.commit()
            return extended

    async def expire_stale_reservations(self, now: datetime | None = None) -> int:
        async with self._session_factory() as session:
            facade = SqlAlchemyQuotaFacadeAdapter(session)
            count = await facade.expire_stale_reservations(now=now)
            await session.commit()
            return count

    async def record_attempt_usage(
        self,
        *,
        user_id: UUID,
        action_type: str,
        requested_model: str = "gemini-3.8-flash",
        resolved_model: str | None = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        thinking_tokens: int = 0,
        latency_ms: int = 0,
        status: Literal["SUCCESS", "FAILED", "RATE_LIMITED", "TIMEOUT"] = "SUCCESS",
        usage_completeness: Literal["COMPLETE", "PARTIAL", "UNKNOWN"] = "COMPLETE",
        usage_source: Literal[
            "GATEWAY_TELEMETRY", "CACHE", "ESTIMATED", "UNKNOWN"
        ] = "GATEWAY_TELEMETRY",
        error_code: str | None = None,
        error_message: str | None = None,
        attempt_no: int = 1,
        idempotency_key: str | None = None,
        reservation_id: UUID | None = None,
        pricing_override: ModelPricingOverride | None = None,
    ) -> Any:
        async with self._session_factory() as session:
            facade = SqlAlchemyQuotaFacadeAdapter(session)
            res = await facade.record_attempt_usage(
                user_id=user_id,
                action_type=action_type,
                requested_model=requested_model,
                resolved_model=resolved_model,
                pricing_override=pricing_override,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                thinking_tokens=thinking_tokens,
                latency_ms=latency_ms,
                status=status,
                usage_completeness=usage_completeness,
                usage_source=usage_source,
                error_code=error_code,
                error_message=error_message,
                attempt_no=attempt_no,
                idempotency_key=idempotency_key,
                reservation_id=reservation_id,
            )
            await session.commit()
            return res
