"""Open and fail the one-credit AI jobs behind overdue recovery (UC-23) and the reset ritual (UC-24)."""

import logging
from collections.abc import Callable
from uuid import UUID

from src.account.public_api import QuotaFacadePort
from src.planning.application.dtos.planning_dtos import SseJobTicketDTO
from src.planning.application.ports.sse_job_port import (
    IdempotencySlotClaim,
    SseJobPort,
    claim_idempotency_slot_with_wait,
)
from src.shared_kernel.application.uow import AsyncUnitOfWork
from src.shared_kernel.domain.base import generate_uuid7

logger = logging.getLogger(__name__)


def job_progress(stage: str, percent: int, text: str) -> dict[str, object]:
    return {"stage": stage, "progress": percent, "delta_text": text, "deltaText": text}


async def open_ai_planning_job(
    *,
    user_id: UUID,
    roadmap_id: UUID,
    job_type: str,
    operation_type: str,
    reserved_message: str,
    check_allowed: Callable[[], object],
    idempotency_key: str | None,
    quota: QuotaFacadePort,
    sse: SseJobPort,
    uow: AsyncUnitOfWork,
) -> SseJobTicketDTO:
    """Hold one AI credit and open the job. `check_allowed` raises before any credit is held."""
    operation = f"{job_type}:{roadmap_id}"
    key = (idempotency_key or "").strip() or None
    claim: IdempotencySlotClaim | None = None
    if key is not None:
        claim, existing = await claim_idempotency_slot_with_wait(
            sse, user_id=user_id, operation=operation, idempotency_key=key
        )
        if existing is not None:
            return SseJobTicketDTO(
                job_id=existing.job_id,
                reservation_id=existing.reservation_id,
                roadmap_id=existing.roadmap_id,
                job_type=existing.job_type,
                status=existing.status,
                stream_url=f"/api/v1/roadmaps/jobs/{existing.job_id}/stream",
                is_existing=True,
            )
    token = claim.token if claim is not None else None
    job_id = generate_uuid7()
    committed = False
    try:
        check_allowed()
        async with uow:
            reservation_id = await quota.reserve_quota(
                user_id=user_id, operation_type=operation_type, cost=1, ttl_seconds=120
            )
            await sse.create_job(
                job_id=job_id,
                user_id=user_id,
                roadmap_id=roadmap_id,
                reservation_id=reservation_id,
                job_type=job_type,
                operation=operation,
                idempotency_key=key,
                register_idempotency=False,
            )
            await sse.append_event(
                job_id=job_id,
                event="stage",
                status="RESERVED",
                data=job_progress("RESERVED", 10, reserved_message),
            )
            await uow.commit()
            committed = True
        if key is not None and token is not None:
            await sse.finalize_idempotency_slot(
                user_id=user_id,
                operation=operation,
                idempotency_key=key,
                token=token,
                job_id=job_id,
            )
    except BaseException:
        if not committed and key is not None and token is not None:
            try:
                await sse.release_idempotency_slot(
                    user_id=user_id, operation=operation, idempotency_key=key, token=token
                )
            except Exception:
                logger.warning("ai_planning_job_slot_release_failed")
        raise
    return SseJobTicketDTO(
        job_id=job_id,
        reservation_id=reservation_id,
        roadmap_id=roadmap_id,
        job_type=job_type,
        status="RESERVED",
        stream_url=f"/api/v1/roadmaps/jobs/{job_id}/stream",
    )


async def fail_ai_planning_job(
    *,
    job_id: UUID,
    reservation_id: UUID,
    code: str,
    message: str,
    quota: QuotaFacadePort,
    sse: SseJobPort,
    uow: AsyncUnitOfWork,
) -> None:
    """Give the credit back, then tell the learner."""
    await uow.rollback()
    try:
        async with uow:
            await quota.release_reservation(reservation_id, reason=code)
            await uow.commit()
    except Exception as exc:
        # The stale-reservation sweeper returns the credit if this fails.
        logger.warning(
            "ai_planning_job_release_failed",
            extra={"job_id": str(job_id), "error_type": type(exc).__name__},
        )
    await sse.append_event(
        job_id=job_id,
        event="failed",
        status="FAILED",
        data={"stage": "FAILED", "progress": 100, "error": message, "error_code": code},
    )
