import asyncio
import contextlib
import json
import logging
import time
from collections.abc import AsyncGenerator, AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import redis.asyncio as aioredis
from uuid6 import uuid7

from src.planning.application.ports.sse_job_port import (
    DEFAULT_SSE_STREAM_TIMEOUT_SECONDS,
    IdempotencySlotClaim,
    SseEventRecord,
    SseJobNotFoundError,
    SseJobPort,
    SseJobRecord,
)
from src.shared_kernel.config import get_settings

logger = logging.getLogger(__name__)

TERMINAL_JOB_STATUSES: frozenset[str] = frozenset({"COMPLETED", "FAILED"})
DEFAULT_SSE_KEEPALIVE_INTERVAL_SECONDS: float = 10.0
SSE_KEEPALIVE_COMMENT: str = ": keepalive\n\n"
_PENDING_PREFIX: str = "PENDING:"

_LUA_CLAIM_IDEMPOTENCY = """
local ok = redis.call("SET", KEYS[1], ARGV[1], "NX", "EX", tonumber(ARGV[2]))
if ok then
    return {1, ARGV[1]}
end
return {0, redis.call("GET", KEYS[1]) or ""}
"""

_LUA_FINALIZE_IDEMPOTENCY = """
if redis.call("GET", KEYS[1]) == ARGV[1] then
    redis.call("SET", KEYS[1], ARGV[2], "EX", tonumber(ARGV[3]))
    return 1
end
return 0
"""

_LUA_RELEASE_IDEMPOTENCY = """
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
"""

_ATOMIC_APPEND_EVENT_LUA = """
local raw_meta = redis.call("GET", KEYS[1])
if not raw_meta then
    return {"NOT_FOUND"}
end
local meta = cjson.decode(raw_meta)
local current_status = meta["status"]
if current_status == "COMPLETED" or current_status == "FAILED" then
    return {"REJECTED_TERMINAL", tostring(current_status), tostring(redis.call("LLEN", KEYS[2]))}
end
local next_id = tonumber(redis.call("LLEN", KEYS[2])) + 1
if ARGV[2] ~= "" then
    meta["status"] = ARGV[2]
elseif current_status == "RESERVED" then
    meta["status"] = "STREAMING"
end
meta["updated_at"] = ARGV[4]
local data_decoded = cjson.decode(ARGV[3])
local data_json = ARGV[3]
local injected = {}
if data_decoded["id"] == nil then
    table.insert(injected, '"id":' .. tostring(next_id))
end
if data_decoded["event"] == nil then
    table.insert(injected, '"event":' .. cjson.encode(ARGV[1]))
end
if #injected > 0 then
    local prefix = table.concat(injected, ",")
    local trimmed = string.match(data_json, "^%s*(.-)%s*$")
    if trimmed == "{}" then
        data_json = "{" .. prefix .. "}"
    else
        data_json = "{" .. prefix .. "," .. string.sub(trimmed, 2)
    end
end
local serialized = '{"id":' .. tostring(next_id) .. ',"event":' .. cjson.encode(ARGV[1]) .. ',"data":' .. data_json .. '}'
local ttl = tonumber(ARGV[5])
redis.call("RPUSH", KEYS[2], serialized)
redis.call("EXPIRE", KEYS[2], ttl)
redis.call("SET", KEYS[1], cjson.encode(meta), "EX", ttl)
return {"ACCEPTED", tostring(next_id), tostring(meta["status"])}
"""


async def stream_sse_wire_with_keepalive(
    event_stream: AsyncIterator[SseEventRecord],
    *,
    keepalive_interval_seconds: float = DEFAULT_SSE_KEEPALIVE_INTERVAL_SECONDS,
) -> AsyncGenerator[str, None]:
    """Yield SSE wire frames from `event_stream` with periodic `: keepalive` comments on silence."""
    interval = max(0.01, float(keepalive_interval_seconds))

    async def _pull_next() -> SseEventRecord:
        return await event_stream.__anext__()

    pending_next: asyncio.Task[SseEventRecord] | None = None
    try:
        while True:
            if pending_next is None:
                pending_next = asyncio.create_task(_pull_next())
            done, _ = await asyncio.wait({pending_next}, timeout=interval)
            if not done:
                yield SSE_KEEPALIVE_COMMENT
                continue
            try:
                ev = pending_next.result()
            except StopAsyncIteration:
                pending_next = None
                return
            pending_next = None
            yield ev.format_sse()
    finally:
        if pending_next is not None and not pending_next.done():
            pending_next.cancel()
            with contextlib.suppress(asyncio.CancelledError, StopAsyncIteration):
                await pending_next
        aclose = getattr(event_stream, "aclose", None)
        if callable(aclose):
            with contextlib.suppress(Exception):
                await aclose()


class InMemorySseJobStore(SseJobPort):
    """In-memory 2-Stage SSE Job Store supporting 24h Idempotency-Key & Last-Event-ID replay (ADR-005)."""

    def __init__(self, *, eviction_interval_seconds: float = 60.0) -> None:
        self._jobs: dict[UUID, SseJobRecord] = {}
        self._job_expires_at: dict[UUID, datetime] = {}
        self._idempotency_map: dict[tuple[UUID, str, str], tuple[str, datetime]] = {}
        self._idempotency_lock = asyncio.Lock()
        self._condition_map: dict[UUID, asyncio.Condition] = {}
        self._eviction_interval_seconds: float = max(0.0, float(eviction_interval_seconds))
        self._last_eviction_monotonic: float = time.monotonic()

    def clear(self) -> None:
        self._jobs.clear()
        self._job_expires_at.clear()
        self._idempotency_map.clear()
        self._condition_map.clear()

    def evict_expired(self, *, now: datetime | None = None, force: bool = False) -> int:
        """Evict expired jobs, conditions, and idempotency keys to bound memory usage."""
        monotonic_now = time.monotonic()
        if not force and (
            monotonic_now - self._last_eviction_monotonic < self._eviction_interval_seconds
        ):
            return 0

        self._last_eviction_monotonic = monotonic_now
        current_time = now or datetime.now(UTC)
        evicted = 0

        expired_job_ids = [
            jid for jid, exp in list(self._job_expires_at.items()) if current_time >= exp
        ]
        for jid in expired_job_ids:
            self._job_expires_at.pop(jid, None)
            if self._jobs.pop(jid, None) is not None:
                evicted += 1
            self._condition_map.pop(jid, None)

        orphan_cond_ids = [jid for jid in list(self._condition_map.keys()) if jid not in self._jobs]
        for jid in orphan_cond_ids:
            self._condition_map.pop(jid, None)

        expired_idem_keys = [
            comp for comp, (_, exp) in list(self._idempotency_map.items()) if current_time >= exp
        ]
        for comp in expired_idem_keys:
            if self._idempotency_map.pop(comp, None) is not None:
                evicted += 1

        return evicted

    def _get_condition(self, job_id: UUID) -> asyncio.Condition:
        cond = self._condition_map.get(job_id)
        if cond is None:
            cond = asyncio.Condition()
            self._condition_map[job_id] = cond
        return cond

    async def get_by_idempotency_key(
        self,
        *,
        user_id: UUID,
        operation: str,
        idempotency_key: str,
    ) -> SseJobRecord | None:
        self.evict_expired()
        cleaned_key = (idempotency_key or "").strip()
        if not cleaned_key:
            return None

        composite = (user_id, operation.strip().upper(), cleaned_key)
        entry = self._idempotency_map.get(composite)
        if entry is None:
            return None

        raw_value, expires_at = entry
        now = datetime.now(UTC)
        if now >= expires_at:
            self._idempotency_map.pop(composite, None)
            return None

        if raw_value.startswith(_PENDING_PREFIX):
            return None

        try:
            job_id = UUID(raw_value)
        except ValueError:
            return None

        job = self._jobs.get(job_id)
        if job is None or job.user_id != user_id:
            return None
        return job

    async def claim_idempotency_slot(
        self,
        *,
        user_id: UUID,
        operation: str,
        idempotency_key: str,
        pending_ttl_seconds: int = 30,
    ) -> IdempotencySlotClaim:
        self.evict_expired()
        cleaned_key = (idempotency_key or "").strip()
        if not cleaned_key:
            return IdempotencySlotClaim(acquired=True, token=None)

        composite = (user_id, operation.strip().upper(), cleaned_key)
        token = uuid7().hex
        pending_val = f"{_PENDING_PREFIX}{token}"
        now = datetime.now(UTC)

        async with self._idempotency_lock:
            entry = self._idempotency_map.get(composite)
            if entry is not None:
                raw_value, expires_at = entry
                if now >= expires_at:
                    self._idempotency_map.pop(composite, None)
                elif raw_value.startswith(_PENDING_PREFIX):
                    return IdempotencySlotClaim(acquired=False, in_progress=True)
                else:
                    try:
                        existing_id = UUID(raw_value)
                        job = self._jobs.get(existing_id)
                    except ValueError:
                        job = None
                    if job is not None and job.user_id == user_id:
                        return IdempotencySlotClaim(
                            acquired=False,
                            existing_job=job,
                            in_progress=False,
                        )
                    self._idempotency_map.pop(composite, None)

            self._idempotency_map[composite] = (
                pending_val,
                now + timedelta(seconds=max(1, pending_ttl_seconds)),
            )
            return IdempotencySlotClaim(acquired=True, token=token)

    async def finalize_idempotency_slot(
        self,
        *,
        user_id: UUID,
        operation: str,
        idempotency_key: str,
        token: str,
        job_id: UUID,
        ttl_seconds: int = 86400,
    ) -> bool:
        cleaned_key = (idempotency_key or "").strip()
        if not cleaned_key or not token:
            return False

        composite = (user_id, operation.strip().upper(), cleaned_key)
        expected = f"{_PENDING_PREFIX}{token}"
        now = datetime.now(UTC)
        async with self._idempotency_lock:
            entry = self._idempotency_map.get(composite)
            if entry is None or entry[0] != expected:
                return False
            self._idempotency_map[composite] = (
                str(job_id),
                now + timedelta(seconds=max(1, ttl_seconds)),
            )
            return True

    async def release_idempotency_slot(
        self,
        *,
        user_id: UUID,
        operation: str,
        idempotency_key: str,
        token: str,
    ) -> bool:
        cleaned_key = (idempotency_key or "").strip()
        if not cleaned_key or not token:
            return False

        composite = (user_id, operation.strip().upper(), cleaned_key)
        expected = f"{_PENDING_PREFIX}{token}"
        async with self._idempotency_lock:
            entry = self._idempotency_map.get(composite)
            if entry is None or entry[0] != expected:
                return False
            self._idempotency_map.pop(composite, None)
            return True

    async def create_job(
        self,
        *,
        job_id: UUID,
        user_id: UUID,
        roadmap_id: UUID,
        reservation_id: UUID,
        job_type: str,
        operation: str,
        idempotency_key: str | None = None,
        ttl_seconds: int = 86400,
        register_idempotency: bool = True,
    ) -> SseJobRecord:
        self.evict_expired()
        now = datetime.now(UTC)
        ttl_delta = timedelta(seconds=max(1, ttl_seconds))
        record = SseJobRecord(
            job_id=job_id,
            user_id=user_id,
            roadmap_id=roadmap_id,
            reservation_id=reservation_id,
            job_type=job_type,
            status="RESERVED",
            created_at=now,
            updated_at=now,
            events=[],
        )
        self._jobs[job_id] = record
        self._job_expires_at[job_id] = now + ttl_delta
        if register_idempotency and idempotency_key and idempotency_key.strip():
            composite = (user_id, operation.strip().upper(), idempotency_key.strip())
            self._idempotency_map[composite] = (
                str(job_id),
                now + ttl_delta,
            )
        return record

    async def get_job_for_user(
        self,
        *,
        job_id: UUID,
        user_id: UUID,
    ) -> SseJobRecord:
        self.evict_expired()
        expires_at = self._job_expires_at.get(job_id)
        if expires_at is not None and datetime.now(UTC) >= expires_at:
            self._jobs.pop(job_id, None)
            self._job_expires_at.pop(job_id, None)
            self._condition_map.pop(job_id, None)
            raise SseJobNotFoundError()
        job = self._jobs.get(job_id)
        if job is None or job.user_id != user_id:
            raise SseJobNotFoundError()
        return job

    async def append_event(
        self,
        *,
        job_id: UUID,
        event: str,
        data: dict[str, Any],
        status: str | None = None,
    ) -> SseEventRecord:
        if job_id not in self._jobs:
            raise SseJobNotFoundError()

        cond = self._get_condition(job_id)
        async with cond:
            job = self._jobs.get(job_id)
            if job is None:
                raise SseJobNotFoundError()

            next_status = status
            if next_status is None:
                if event == "completed":
                    next_status = "COMPLETED"
                elif event == "failed":
                    next_status = "FAILED"

            if job.status in TERMINAL_JOB_STATUSES:
                logger.warning(
                    "sse_event_rejected_after_terminal",
                    extra={
                        "job_id": str(job_id),
                        "current_status": job.status,
                        "attempted_event": event,
                        "attempted_status": next_status or job.status,
                    },
                )
                if job.events:
                    return job.events[-1]
                return SseEventRecord(
                    id=0,
                    event=job.status.lower(),
                    data={
                        "id": 0,
                        "event": job.status.lower(),
                        "stage": job.status,
                        "accepted": False,
                    },
                )

            next_id = len(job.events) + 1
            enriched_data = dict(data)
            enriched_data.setdefault("id", next_id)
            enriched_data.setdefault("event", event)

            event_record = SseEventRecord(
                id=next_id,
                event=event,
                data=enriched_data,
            )
            job.events.append(event_record)
            if next_status is not None:
                job.status = next_status
            elif job.status == "RESERVED":
                job.status = "STREAMING"
            job.updated_at = datetime.now(UTC)

            cond.notify_all()
            return event_record

    async def stream_events(
        self,
        *,
        job_id: UUID,
        user_id: UUID,
        last_event_id: int | None = None,
        timeout_seconds: float = DEFAULT_SSE_STREAM_TIMEOUT_SECONDS,
    ) -> AsyncIterator[SseEventRecord]:
        job = await self.get_job_for_user(job_id=job_id, user_id=user_id)
        cursor = int(last_event_id) if last_event_id is not None else 0
        cond = self._get_condition(job_id)
        deadline = asyncio.get_running_loop().time() + timeout_seconds

        while True:
            pending = [ev for ev in job.events if ev.id > cursor]
            for ev in pending:
                cursor = ev.id
                yield ev
                if ev.event in ("completed", "failed") or ev.data.get("stage") in (
                    "COMPLETED",
                    "FAILED",
                ):
                    return

            if job.status in TERMINAL_JOB_STATUSES and all(ev.id <= cursor for ev in job.events):
                return

            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                return

            try:
                async with cond:
                    await asyncio.wait_for(cond.wait(), timeout=min(remaining, 1.0))
            except TimeoutError:
                if job.status in TERMINAL_JOB_STATUSES:
                    continue

    def stream_sse_wire(
        self,
        *,
        job_id: UUID,
        user_id: UUID,
        last_event_id: int | None = None,
        timeout_seconds: float = DEFAULT_SSE_STREAM_TIMEOUT_SECONDS,
        keepalive_interval_seconds: float = DEFAULT_SSE_KEEPALIVE_INTERVAL_SECONDS,
    ) -> AsyncGenerator[str, None]:
        """Yield SSE wire frames with periodic keepalive comments while keeping `stream_events` intact."""
        return stream_sse_wire_with_keepalive(
            self.stream_events(
                job_id=job_id,
                user_id=user_id,
                last_event_id=last_event_id,
                timeout_seconds=timeout_seconds,
            ),
            keepalive_interval_seconds=keepalive_interval_seconds,
        )


class RedisSseJobStore(SseJobPort):
    """Redis-backed 2-Stage SSE Job Store with automatic fallback to InMemorySseJobStore."""

    def __init__(
        self,
        redis_url: str | None = None,
        fallback_store: InMemorySseJobStore | None = None,
    ) -> None:
        settings = get_settings()
        self._redis_url = redis_url or settings.redis_url
        self._fallback = fallback_store or default_in_memory_sse_job_store
        self._client: aioredis.Redis | None = None
        self._redis_retry_after: float = 0.0
        self._stub_append_lock = asyncio.Lock()

    def _redis_temporarily_disabled(self) -> bool:
        return time.monotonic() < self._redis_retry_after

    def _mark_redis_unavailable(self) -> None:
        self._redis_retry_after = time.monotonic() + 15.0

    def _get_client(self) -> aioredis.Redis | None:
        if self._redis_temporarily_disabled():
            return None
        if self._client is None:
            self._client = aioredis.from_url(
                self._redis_url,
                decode_responses=True,
                socket_connect_timeout=0.3,
                socket_timeout=1.5,
            )
        return self._client

    def get_redis_client(self) -> aioredis.Redis | None:
        """Return the lazily initialized Redis client, or None if temporarily unavailable."""
        return self._get_client()

    @staticmethod
    def _job_meta_key(job_id: UUID) -> str:
        return f"sse:job:{job_id}:meta"

    @staticmethod
    def _job_events_key(job_id: UUID) -> str:
        return f"sse:job:{job_id}:events"

    @staticmethod
    def _idem_key(user_id: UUID, operation: str, idempotency_key: str) -> str:
        return f"sse:idem:{user_id}:{operation.strip().upper()}:{idempotency_key.strip()}"

    async def get_by_idempotency_key(
        self,
        *,
        user_id: UUID,
        operation: str,
        idempotency_key: str,
    ) -> SseJobRecord | None:
        mem_hit = await self._fallback.get_by_idempotency_key(
            user_id=user_id,
            operation=operation,
            idempotency_key=idempotency_key,
        )
        if mem_hit is not None:
            return mem_hit

        cleaned_key = (idempotency_key or "").strip()
        if not cleaned_key:
            return None

        try:
            client = self._get_client()
            if client is None:
                return None
            raw_val = await client.get(self._idem_key(user_id, operation, cleaned_key))
            if not raw_val or str(raw_val).startswith(_PENDING_PREFIX):
                return None
            return await self.get_job_for_user(job_id=UUID(str(raw_val)), user_id=user_id)
        except (SseJobNotFoundError, ValueError):
            return None
        except Exception:
            self._mark_redis_unavailable()
            return None

    async def claim_idempotency_slot(
        self,
        *,
        user_id: UUID,
        operation: str,
        idempotency_key: str,
        pending_ttl_seconds: int = 30,
    ) -> IdempotencySlotClaim:
        cleaned_key = (idempotency_key or "").strip()
        if not cleaned_key:
            return IdempotencySlotClaim(acquired=True, token=None)

        redis_key = self._idem_key(user_id, operation, cleaned_key)
        token = uuid7().hex
        pending_val = f"{_PENDING_PREFIX}{token}"
        ttl = max(1, int(pending_ttl_seconds))

        try:
            client = self._get_client()
            if client is not None:
                for _ in range(2):
                    res = await client.eval(_LUA_CLAIM_IDEMPOTENCY, 1, redis_key, pending_val, ttl)
                    acquired_flag = int(res[0]) if isinstance(res, (list, tuple)) and res else 0
                    if acquired_flag == 1:
                        return IdempotencySlotClaim(acquired=True, token=token)

                    current_val = (
                        str(res[1])
                        if isinstance(res, (list, tuple)) and len(res) > 1 and res[1] is not None
                        else ""
                    )
                    if not current_val:
                        continue
                    if current_val.startswith(_PENDING_PREFIX):
                        return IdempotencySlotClaim(acquired=False, in_progress=True)
                    try:
                        existing_job = await self.get_job_for_user(
                            job_id=UUID(current_val),
                            user_id=user_id,
                        )
                        return IdempotencySlotClaim(
                            acquired=False,
                            existing_job=existing_job,
                            in_progress=False,
                        )
                    except (SseJobNotFoundError, ValueError):
                        await client.eval(_LUA_RELEASE_IDEMPOTENCY, 1, redis_key, current_val)
                        continue
                return IdempotencySlotClaim(acquired=False, in_progress=True)
        except Exception:
            self._mark_redis_unavailable()

        return await self._fallback.claim_idempotency_slot(
            user_id=user_id,
            operation=operation,
            idempotency_key=cleaned_key,
            pending_ttl_seconds=ttl,
        )

    async def finalize_idempotency_slot(
        self,
        *,
        user_id: UUID,
        operation: str,
        idempotency_key: str,
        token: str,
        job_id: UUID,
        ttl_seconds: int = 86400,
    ) -> bool:
        cleaned_key = (idempotency_key or "").strip()
        if not cleaned_key or not token:
            return False

        redis_key = self._idem_key(user_id, operation, cleaned_key)
        expected = f"{_PENDING_PREFIX}{token}"
        ttl = max(1, int(ttl_seconds))
        mem_done = await self._fallback.finalize_idempotency_slot(
            user_id=user_id,
            operation=operation,
            idempotency_key=cleaned_key,
            token=token,
            job_id=job_id,
            ttl_seconds=ttl,
        )
        try:
            client = self._get_client()
            if client is not None:
                res = await client.eval(
                    _LUA_FINALIZE_IDEMPOTENCY,
                    1,
                    redis_key,
                    expected,
                    str(job_id),
                    ttl,
                )
                return bool(int(res or 0))
        except Exception:
            self._mark_redis_unavailable()
        return mem_done

    async def release_idempotency_slot(
        self,
        *,
        user_id: UUID,
        operation: str,
        idempotency_key: str,
        token: str,
    ) -> bool:
        cleaned_key = (idempotency_key or "").strip()
        if not cleaned_key or not token:
            return False

        redis_key = self._idem_key(user_id, operation, cleaned_key)
        expected = f"{_PENDING_PREFIX}{token}"
        mem_released = await self._fallback.release_idempotency_slot(
            user_id=user_id,
            operation=operation,
            idempotency_key=cleaned_key,
            token=token,
        )
        try:
            client = self._get_client()
            if client is not None:
                res = await client.eval(_LUA_RELEASE_IDEMPOTENCY, 1, redis_key, expected)
                return bool(int(res or 0))
        except Exception:
            self._mark_redis_unavailable()
        return mem_released

    async def create_job(
        self,
        *,
        job_id: UUID,
        user_id: UUID,
        roadmap_id: UUID,
        reservation_id: UUID,
        job_type: str,
        operation: str,
        idempotency_key: str | None = None,
        ttl_seconds: int = 86400,
        register_idempotency: bool = True,
    ) -> SseJobRecord:
        now = datetime.now(UTC)
        record = SseJobRecord(
            job_id=job_id,
            user_id=user_id,
            roadmap_id=roadmap_id,
            reservation_id=reservation_id,
            job_type=job_type,
            status="RESERVED",
            created_at=now,
            updated_at=now,
            events=[],
        )
        try:
            client = self._get_client()
            if client is not None:
                meta = {
                    "job_id": str(record.job_id),
                    "user_id": str(record.user_id),
                    "roadmap_id": str(record.roadmap_id),
                    "reservation_id": str(record.reservation_id),
                    "job_type": record.job_type,
                    "status": record.status,
                    "created_at": record.created_at.isoformat(),
                    "updated_at": record.updated_at.isoformat(),
                }
                await client.set(
                    self._job_meta_key(job_id),
                    json.dumps(meta),
                    ex=max(1, ttl_seconds),
                )
                if register_idempotency and idempotency_key and idempotency_key.strip():
                    await client.set(
                        self._idem_key(user_id, operation, idempotency_key),
                        str(job_id),
                        ex=max(1, ttl_seconds),
                    )
                return record
        except Exception:
            self._mark_redis_unavailable()

        return await self._fallback.create_job(
            job_id=job_id,
            user_id=user_id,
            roadmap_id=roadmap_id,
            reservation_id=reservation_id,
            job_type=job_type,
            operation=operation,
            idempotency_key=idempotency_key,
            ttl_seconds=ttl_seconds,
            register_idempotency=register_idempotency,
        )

    async def get_job_for_user(
        self,
        *,
        job_id: UUID,
        user_id: UUID,
    ) -> SseJobRecord:
        try:
            return await self._fallback.get_job_for_user(job_id=job_id, user_id=user_id)
        except SseJobNotFoundError:
            pass

        try:
            client = self._get_client()
            if client is None:
                raise SseJobNotFoundError()
            raw_meta = await client.get(self._job_meta_key(job_id))
            if not raw_meta:
                raise SseJobNotFoundError()
            meta = json.loads(raw_meta)
            if UUID(meta["user_id"]) != user_id:
                raise SseJobNotFoundError()
            raw_events = await client.lrange(self._job_events_key(job_id), 0, -1)
            events = [
                SseEventRecord(
                    id=int(ev_dict["id"]),
                    event=str(ev_dict["event"]),
                    data=dict(ev_dict["data"]),
                )
                for ev_dict in (json.loads(item) for item in raw_events)
            ]
            return SseJobRecord(
                job_id=UUID(meta["job_id"]),
                user_id=UUID(meta["user_id"]),
                roadmap_id=UUID(meta["roadmap_id"]),
                reservation_id=UUID(meta["reservation_id"]),
                job_type=str(meta["job_type"]),
                status=str(meta["status"]),
                created_at=datetime.fromisoformat(meta["created_at"]),
                updated_at=datetime.fromisoformat(meta["updated_at"]),
                events=events,
            )
        except SseJobNotFoundError:
            raise
        except Exception as exc:
            self._mark_redis_unavailable()
            raise SseJobNotFoundError() from exc

    async def _read_last_terminal_event(
        self,
        *,
        client: aioredis.Redis,
        events_key: str,
        current_status: str,
        last_len: int,
    ) -> SseEventRecord:
        lindex_fn = getattr(client, "lindex", None)
        if callable(lindex_fn):
            raw_last = await lindex_fn(events_key, -1)
            if raw_last:
                ev_dict = json.loads(raw_last)
                return SseEventRecord(
                    id=int(ev_dict["id"]),
                    event=str(ev_dict["event"]),
                    data=dict(ev_dict["data"]),
                )
        elif callable(getattr(client, "lrange", None)):
            raw_items = await client.lrange(events_key, -1, -1)
            if raw_items:
                ev_dict = json.loads(raw_items[-1])
                return SseEventRecord(
                    id=int(ev_dict["id"]),
                    event=str(ev_dict["event"]),
                    data=dict(ev_dict["data"]),
                )
        return SseEventRecord(
            id=last_len,
            event=current_status.lower(),
            data={
                "id": last_len,
                "event": current_status.lower(),
                "stage": current_status,
                "accepted": False,
            },
        )

    async def append_event(
        self,
        *,
        job_id: UUID,
        event: str,
        data: dict[str, Any],
        status: str | None = None,
    ) -> SseEventRecord:
        next_status = status
        if next_status is None:
            if event == "completed":
                next_status = "COMPLETED"
            elif event == "failed":
                next_status = "FAILED"

        now_iso = datetime.now(UTC).isoformat()
        data_json = json.dumps(data, ensure_ascii=False)
        ttl_seconds = 86400

        try:
            client = self._get_client()
            if client is not None:
                meta_key = self._job_meta_key(job_id)
                events_key = self._job_events_key(job_id)
                eval_fn = getattr(client, "eval", None)
                if callable(eval_fn):
                    raw_res = await eval_fn(
                        _ATOMIC_APPEND_EVENT_LUA,
                        2,
                        meta_key,
                        events_key,
                        event,
                        next_status or "",
                        data_json,
                        now_iso,
                        ttl_seconds,
                    )
                    res_list = list(raw_res) if isinstance(raw_res, (list, tuple)) else []
                    outcome = str(res_list[0]) if res_list else "NOT_FOUND"
                    if outcome == "ACCEPTED":
                        accepted_id = int(res_list[1])
                        enriched_data = dict(data)
                        enriched_data.setdefault("id", accepted_id)
                        enriched_data.setdefault("event", event)
                        ev = SseEventRecord(id=accepted_id, event=event, data=enriched_data)
                        with contextlib.suppress(SseJobNotFoundError):
                            await self._fallback.append_event(
                                job_id=job_id,
                                event=event,
                                data=data,
                                status=status,
                            )
                        return ev
                    if outcome == "REJECTED_TERMINAL":
                        current_status = str(res_list[1]) if len(res_list) > 1 else "COMPLETED"
                        last_len = int(res_list[2]) if len(res_list) > 2 else 0
                        logger.warning(
                            "sse_event_rejected_after_terminal",
                            extra={
                                "job_id": str(job_id),
                                "current_status": current_status,
                                "attempted_event": event,
                                "attempted_status": next_status or current_status,
                            },
                        )
                        return await self._read_last_terminal_event(
                            client=client,
                            events_key=events_key,
                            current_status=current_status,
                            last_len=last_len,
                        )
                    return await self._fallback.append_event(
                        job_id=job_id,
                        event=event,
                        data=data,
                        status=status,
                    )

                async with self._stub_append_lock:
                    raw_meta = await client.get(meta_key)
                    if raw_meta:
                        meta = json.loads(raw_meta)
                        current_status = str(meta.get("status") or "")
                        if current_status in TERMINAL_JOB_STATUSES:
                            last_len = int(await client.llen(events_key))
                            logger.warning(
                                "sse_event_rejected_after_terminal",
                                extra={
                                    "job_id": str(job_id),
                                    "current_status": current_status,
                                    "attempted_event": event,
                                    "attempted_status": next_status or current_status,
                                },
                            )
                            return await self._read_last_terminal_event(
                                client=client,
                                events_key=events_key,
                                current_status=current_status,
                                last_len=last_len,
                            )
                        next_id = int(await client.llen(events_key)) + 1
                        enriched_data = dict(data)
                        enriched_data.setdefault("id", next_id)
                        enriched_data.setdefault("event", event)
                        ev = SseEventRecord(id=next_id, event=event, data=enriched_data)
                        if next_status is not None:
                            meta["status"] = next_status
                        elif current_status == "RESERVED":
                            meta["status"] = "STREAMING"
                        meta["updated_at"] = now_iso
                        serialized = json.dumps(
                            {"id": ev.id, "event": ev.event, "data": ev.data},
                            ensure_ascii=False,
                        )
                        await client.rpush(events_key, serialized)
                        await client.expire(events_key, ttl_seconds)
                        await client.set(meta_key, json.dumps(meta), ex=ttl_seconds)
                        with contextlib.suppress(SseJobNotFoundError):
                            await self._fallback.append_event(
                                job_id=job_id,
                                event=event,
                                data=data,
                                status=status,
                            )
                        return ev
                    return await self._fallback.append_event(
                        job_id=job_id,
                        event=event,
                        data=data,
                        status=status,
                    )
        except SseJobNotFoundError:
            raise
        except Exception:
            self._mark_redis_unavailable()
            return await self._fallback.append_event(
                job_id=job_id,
                event=event,
                data=data,
                status=status,
            )

        return await self._fallback.append_event(
            job_id=job_id,
            event=event,
            data=data,
            status=status,
        )

    async def stream_events(
        self,
        *,
        job_id: UUID,
        user_id: UUID,
        last_event_id: int | None = None,
        timeout_seconds: float = DEFAULT_SSE_STREAM_TIMEOUT_SECONDS,
    ) -> AsyncIterator[SseEventRecord]:
        job = await self.get_job_for_user(job_id=job_id, user_id=user_id)
        cursor = int(last_event_id) if last_event_id is not None else 0
        deadline = asyncio.get_running_loop().time() + timeout_seconds

        # Try streaming via Redis when available so cross-process Taskiq workers work seamlessly.
        redis_available = False
        try:
            client = self._get_client()
            if client is not None:
                raw_meta = await client.get(self._job_meta_key(job_id))
                redis_available = bool(raw_meta)
        except Exception:
            self._mark_redis_unavailable()
            redis_available = False

        if not redis_available:
            async for ev in self._fallback.stream_events(
                job_id=job_id,
                user_id=user_id,
                last_event_id=last_event_id,
                timeout_seconds=timeout_seconds,
            ):
                yield ev
            return

        del job
        while True:
            try:
                client = self._get_client()
                if client is None:
                    return
                raw_meta = await client.get(self._job_meta_key(job_id))
                if not raw_meta:
                    return
                meta = json.loads(raw_meta)
                if UUID(meta["user_id"]) != user_id:
                    return
                raw_events = await client.lrange(self._job_events_key(job_id), 0, -1)
                parsed = [
                    SseEventRecord(
                        id=int(ev_dict["id"]),
                        event=str(ev_dict["event"]),
                        data=dict(ev_dict["data"]),
                    )
                    for ev_dict in (json.loads(item) for item in raw_events)
                ]
            except Exception:
                async for ev in self._fallback.stream_events(
                    job_id=job_id,
                    user_id=user_id,
                    last_event_id=cursor if cursor > 0 else last_event_id,
                    timeout_seconds=max(0.1, deadline - asyncio.get_running_loop().time()),
                ):
                    yield ev
                return

            pending = [ev for ev in parsed if ev.id > cursor]
            for ev in pending:
                cursor = ev.id
                yield ev
                if ev.event in ("completed", "failed") or ev.data.get("stage") in (
                    "COMPLETED",
                    "FAILED",
                ):
                    return

            if meta.get("status") in TERMINAL_JOB_STATUSES and all(
                ev.id <= cursor for ev in parsed
            ):
                return

            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                return
            await asyncio.sleep(min(0.1, remaining))

    def stream_sse_wire(
        self,
        *,
        job_id: UUID,
        user_id: UUID,
        last_event_id: int | None = None,
        timeout_seconds: float = DEFAULT_SSE_STREAM_TIMEOUT_SECONDS,
        keepalive_interval_seconds: float = DEFAULT_SSE_KEEPALIVE_INTERVAL_SECONDS,
    ) -> AsyncGenerator[str, None]:
        """Yield SSE wire frames with periodic keepalive comments while keeping `stream_events` intact."""
        return stream_sse_wire_with_keepalive(
            self.stream_events(
                job_id=job_id,
                user_id=user_id,
                last_event_id=last_event_id,
                timeout_seconds=timeout_seconds,
            ),
            keepalive_interval_seconds=keepalive_interval_seconds,
        )


default_in_memory_sse_job_store = InMemorySseJobStore()
default_redis_sse_job_store = RedisSseJobStore(fallback_store=default_in_memory_sse_job_store)
