"""Tier 2 multi-provider Grounded Resource Discovery adapters (Tavily -> Exa -> SearXNG -> Gemini)."""

from __future__ import annotations

import asyncio
import hashlib
import inspect
import json
import os
import re
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Literal
from urllib.parse import urljoin, urlsplit
from weakref import WeakKeyDictionary

import httpx
import structlog

from src.planning.application.knowledge.safe_url_fetcher import SafeUrlFetcher, UnsafeUrlError
from src.planning.application.services.learning_resource_discovery import (
    GroundedResourceDiscoveryPort,
    canonicalize_resource_url,
)
from src.planning.domain.models.knowledge_concept import LearningResource
from src.planning.domain.services.resource_relevance import rank_learning_hits
from src.shared_kernel.application.llm_port import LocalQueueTimeoutError
from src.shared_kernel.config import get_settings
from src.shared_kernel.infrastructure.external_ai.litellm_adapter import (
    acquire_gateway_slot,
    normalize_gateway_endpoint_key,
)

logger = structlog.get_logger(__name__)

DEFAULT_GROUNDED_MODEL = "gemini-2.5-flash"
DEFAULT_TAVILY_BASE_URL = "https://api.tavily.com"
DEFAULT_EXA_BASE_URL = "https://api.exa.ai"
DEFAULT_CACHE_TTL_SECONDS = 86_400  # 24 hours
DEFAULT_MAX_MEMORY_CACHE_ENTRIES = 512
_GOOGLE_AI_STUDIO_HOSTS: frozenset[str] = frozenset({"generativelanguage.googleapis.com"})
_GROUNDING_REDIRECT_HOSTS: frozenset[str] = frozenset(
    {
        "vertexaisearch.cloud.google.com",
    }
)
_BLOCKED_LOW_QUALITY_DOMAINS: frozenset[str] = frozenset(
    {
        "bit.ly",
        "tinyurl.com",
        "t.co",
        "goo.gl",
        "ow.ly",
        "rb.gy",
        "is.gd",
        "pinterest.com",
        "quora.com",
        "chegg.com",
        "coursehero.com",
        "scribd.com",
        "slideshare.net",
        "brainly.com",
        "tiktok.com",
        "facebook.com",
        "instagram.com",
    }
)


def _rewrite_docker_localhost(base_url: str) -> str:
    cleaned = (base_url or "").strip()
    if cleaned and (os.path.exists("/.dockerenv") or os.environ.get("RUNNING_IN_DOCKER")):
        cleaned = re.sub(
            r"^(https?://)(127\.0\.0\.1|localhost)(:\d+|/|$)",
            r"\1host.docker.internal\3",
            cleaned,
        )
    return cleaned


def _is_blocked_or_private_host(hostname: str) -> bool:
    host = (hostname or "").strip().lower().rstrip(".")
    if not host or host == "localhost" or host.endswith((".local", ".internal", ".localhost")):
        return True
    for blocked in _BLOCKED_LOW_QUALITY_DOMAINS:
        if host == blocked or host.endswith(f".{blocked}"):
            return True
    return False


def is_safe_grounded_url(url: str) -> bool:
    """Validate that a Tier 2 grounded candidate URL is HTTPS, non-SSRF, and non-spam."""
    cleaned = (url or "").strip()
    if not cleaned:
        return False
    parsed = urlsplit(cleaned)
    if parsed.scheme.lower() != "https":
        return False
    try:
        host, _ = SafeUrlFetcher.validate_url(cleaned)
    except UnsafeUrlError:
        return False
    return not _is_blocked_or_private_host(host)


def _is_grounding_redirect_url(url: str) -> bool:
    parsed = urlsplit((url or "").strip())
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if host not in _GROUNDING_REDIRECT_HOSTS:
        return False
    return "grounding-api-redirect" in (parsed.path or "").lower()


def _infer_resource_type(url: str, title: str) -> str:
    parsed = urlsplit((url or "").strip())
    host = (parsed.hostname or "").strip().lower()
    combined = f"{parsed.path} {title}".lower()
    if host.endswith(("youtube.com", "youtu.be", "vimeo.com")):
        return "VIDEO"
    if any(tok in combined for tok in ("exercise", "practice", "quiz", "kata", "leetcode")):
        return "PRACTICE"
    if any(tok in combined for tok in ("book", "textbook", "handbook")):
        return "BOOK"
    if any(tok in combined for tok in ("tutorial", "guide", "course", "walkthrough", "learn")):
        return "TUTORIAL"
    return "DOCS"


def _compute_grounded_cache_key(milestone_title: str, concepts: Sequence[str]) -> str:
    norm_title = (milestone_title or "").strip().lower()
    norm_concepts = tuple(sorted(str(c).strip().lower() for c in concepts if str(c).strip()))
    canonical = json.dumps(
        {"milestone_title": norm_title, "concepts": list(norm_concepts)},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return f"focusflow:grounded_resources:v2:{digest}"


def _build_grounded_resource_id(canonical_url: str) -> str:
    digest = hashlib.sha256(canonical_url.encode("utf-8")).hexdigest()[:12]
    return f"grounded_{digest}"


def _serialize_resources(resources: Sequence[LearningResource]) -> str:
    return json.dumps([r.to_dict() for r in resources], ensure_ascii=False, separators=(",", ":"))


def _deserialize_resources(raw: str | bytes) -> list[LearningResource]:
    text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
    parsed = json.loads(text)
    if not isinstance(parsed, list):
        return []
    items: list[LearningResource] = []
    for entry in parsed:
        if not isinstance(entry, dict):
            continue
        url = str(entry.get("url") or "").strip()
        title = str(entry.get("title") or "").strip()
        if not url or not title:
            continue
        items.append(
            LearningResource(
                resource_id=str(entry.get("resource_id") or "").strip(),
                title=title,
                url=url,
                type=str(entry.get("type") or "DOCS").strip() or "DOCS",
                description=str(entry.get("description") or "").strip(),
                domain=str(entry.get("domain") or "").strip(),
                concept_id=str(entry.get("concept_id") or "").strip(),
            )
        )
    return items


class _BoundedTTLCache:
    """Thread-safe bounded LRU + TTL in-memory cache fallback."""

    def __init__(self, *, max_entries: int = DEFAULT_MAX_MEMORY_CACHE_ENTRIES) -> None:
        self._max_entries = max(1, int(max_entries))
        self._lock = threading.Lock()
        self._entries: OrderedDict[str, tuple[float, list[LearningResource]]] = OrderedDict()

    def get(self, key: str) -> list[LearningResource] | None:
        now = time.monotonic()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            expires_at, resources = entry
            if now >= expires_at:
                self._entries.pop(key, None)
                return None
            self._entries.move_to_end(key)
            return list(resources)

    def set(self, key: str, resources: Sequence[LearningResource], *, ttl_seconds: float) -> None:
        expires_at = time.monotonic() + max(1.0, float(ttl_seconds))
        with self._lock:
            self._entries[key] = (expires_at, list(resources))
            self._entries.move_to_end(key)
            while len(self._entries) > self._max_entries:
                self._entries.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()


_SHARED_MEMORY_CACHE = _BoundedTTLCache(max_entries=DEFAULT_MAX_MEMORY_CACHE_ENTRIES)
_SHARED_REDIS_LOCK = threading.Lock()
_SHARED_REDIS_CLIENTS: WeakKeyDictionary[asyncio.AbstractEventLoop, dict[str, Any]] = (
    WeakKeyDictionary()
)


def clear_shared_grounded_memory_cache() -> None:
    """Clear the process-wide in-memory grounded resource cache (primarily for unit tests)."""
    _SHARED_MEMORY_CACHE.clear()


def clear_shared_grounded_redis_clients() -> None:
    """Clear cached per-loop lazy Redis clients (primarily for unit tests)."""
    with _SHARED_REDIS_LOCK:
        _SHARED_REDIS_CLIENTS.clear()


@dataclass
class _GroundedCircuitBreakerState:
    state: Literal["CLOSED", "OPEN", "HALF_OPEN"] = "CLOSED"
    consecutive_failures: int = 0
    opened_at: float | None = None
    half_open_probe_in_flight: bool = False


_GROUNDED_CIRCUIT_BREAKERS_LOCK = threading.Lock()
_GROUNDED_CIRCUIT_BREAKERS: dict[str, _GroundedCircuitBreakerState] = {}


def reset_grounded_circuit_breakers() -> None:
    """Reset process-persistent Tier 2 endpoint circuit breakers (for deterministic tests)."""
    with _GROUNDED_CIRCUIT_BREAKERS_LOCK:
        _GROUNDED_CIRCUIT_BREAKERS.clear()


def get_grounded_circuit_breaker_state(endpoint_key: str) -> dict[str, Any]:
    """Return a snapshot of the process-persistent circuit breaker state for an endpoint."""
    key = (endpoint_key or "").strip() or "google_direct"
    with _GROUNDED_CIRCUIT_BREAKERS_LOCK:
        cb = _GROUNDED_CIRCUIT_BREAKERS.get(key)
        if cb is None:
            return {
                "endpoint_key": key,
                "state": "CLOSED",
                "consecutive_failures": 0,
                "opened_at": None,
                "half_open_probe_in_flight": False,
            }
        return {
            "endpoint_key": key,
            "state": cb.state,
            "consecutive_failures": cb.consecutive_failures,
            "opened_at": cb.opened_at,
            "half_open_probe_in_flight": cb.half_open_probe_in_flight,
        }


def _try_acquire_circuit_slot(
    endpoint_key: str,
    *,
    open_seconds: float,
    now: float,
) -> tuple[bool, bool, Literal["CLOSED", "OPEN", "HALF_OPEN"]]:
    """Atomically check circuit state and claim the single HALF_OPEN probe slot if cooldown elapsed.

    Returns ``(allowed, is_half_open_probe, current_state)``.
    """
    with _GROUNDED_CIRCUIT_BREAKERS_LOCK:
        cb = _GROUNDED_CIRCUIT_BREAKERS.setdefault(endpoint_key, _GroundedCircuitBreakerState())
        if cb.state == "CLOSED":
            return True, False, "CLOSED"
        if cb.state == "OPEN":
            if cb.opened_at is not None and (now - cb.opened_at) >= open_seconds:
                cb.state = "HALF_OPEN"
                cb.half_open_probe_in_flight = True
                return True, True, "HALF_OPEN"
            return False, False, "OPEN"
        # HALF_OPEN: allow strictly 1 probe in flight
        if cb.half_open_probe_in_flight:
            return False, False, "HALF_OPEN"
        cb.half_open_probe_in_flight = True
        return True, True, "HALF_OPEN"


def _record_circuit_success(endpoint_key: str) -> None:
    with _GROUNDED_CIRCUIT_BREAKERS_LOCK:
        cb = _GROUNDED_CIRCUIT_BREAKERS.setdefault(endpoint_key, _GroundedCircuitBreakerState())
        cb.state = "CLOSED"
        cb.consecutive_failures = 0
        cb.opened_at = None
        cb.half_open_probe_in_flight = False


def _record_circuit_provider_failure(
    endpoint_key: str,
    *,
    failure_threshold: int,
    now: float,
) -> Literal["CLOSED", "OPEN", "HALF_OPEN"]:
    threshold = max(1, int(failure_threshold))
    with _GROUNDED_CIRCUIT_BREAKERS_LOCK:
        cb = _GROUNDED_CIRCUIT_BREAKERS.setdefault(endpoint_key, _GroundedCircuitBreakerState())
        cb.half_open_probe_in_flight = False
        if cb.state == "HALF_OPEN":
            cb.state = "OPEN"
            cb.opened_at = now
            cb.consecutive_failures = max(threshold, cb.consecutive_failures + 1)
            return cb.state
        cb.consecutive_failures += 1
        if cb.consecutive_failures >= threshold:
            cb.state = "OPEN"
            cb.opened_at = now
        return cb.state


def _release_circuit_probe_without_failure(
    endpoint_key: str,
    *,
    is_half_open_probe: bool,
) -> None:
    """Release HALF_OPEN probe lock on CancelledError or local queue timeout without counting a failure."""
    if not is_half_open_probe:
        return
    with _GROUNDED_CIRCUIT_BREAKERS_LOCK:
        cb = _GROUNDED_CIRCUIT_BREAKERS.get(endpoint_key)
        if cb is not None and cb.state == "HALF_OPEN":
            cb.half_open_probe_in_flight = False


def _classify_provider_failure(exc: Exception) -> str:
    if isinstance(exc, (TimeoutError, httpx.TimeoutException)):
        return "UPSTREAM_REQUEST_TIMEOUT"
    status_code: int | None = None
    if isinstance(exc, httpx.HTTPStatusError):
        status_code = exc.response.status_code
    if status_code is None:
        raw_status = getattr(exc, "status_code", None)
        if isinstance(raw_status, int):
            status_code = raw_status
    if status_code is None and isinstance(getattr(exc, "code", None), int):
        status_code = getattr(exc, "code", None)
    err_str = str(exc)
    err_lower = err_str.lower()
    if status_code in (401, 403):
        return "UPSTREAM_AUTH_ERROR"
    if status_code == 429 or "429" in err_str or "resource_exhausted" in err_lower:
        return "UPSTREAM_RATE_LIMITED"
    if status_code == 503 or "503" in err_str or "unavailable" in err_lower:
        return "UPSTREAM_UNAVAILABLE"
    if (isinstance(status_code, int) and status_code >= 500) or "500" in err_str:
        return "UPSTREAM_HTTP_5XX"
    if "googlesearch" in err_lower or "google_search" in err_lower or "not supported" in err_lower:
        return "UNSUPPORTED_GROUNDING_TOOL"
    return "UPSTREAM_PROVIDER_ERROR"


_PROBE_WINDOW_SECONDS = 1.5
_CATALOG_KEY_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)+")


def _build_search_query(
    *,
    goal_title: str,
    milestone_title: str,
    concepts: Sequence[str],
) -> str:
    """Build a concise, language-neutral search query from milestone context."""
    parts: list[str] = []
    clean_milestone = " ".join((milestone_title or "").split())
    clean_goal = " ".join((goal_title or "").split())
    if clean_milestone:
        parts.append(clean_milestone[:120])
    seen_lower = clean_milestone.lower()
    added_concepts = 0
    for raw in concepts:
        # Catalog keys such as "http-rest-fundamentals" mean nothing to a search engine.
        term = " ".join(str(raw).replace("_", " ").split())
        if _CATALOG_KEY_RE.fullmatch(term):
            term = term.replace("-", " ")
        if not term or term.lower() in seen_lower:
            continue
        parts.append(term[:50])
        seen_lower = f"{seen_lower} {term.lower()}"
        added_concepts += 1
        if added_concepts >= 4:
            break
    if clean_goal and clean_goal.lower() not in seen_lower and len(" ".join(parts)) < 50:
        parts.append(clean_goal[:60])
    return " ".join(parts).strip()[:240]


def _is_valid_searxng_base_url(base_url: str) -> bool:
    """Validate that a SearXNG base URL is a clean HTTP/HTTPS origin without credentials."""
    cleaned = (base_url or "").strip()
    if not cleaned:
        return False
    try:
        parsed = urlsplit(cleaned)
        _ = parsed.port
    except ValueError:
        return False
    if parsed.scheme.lower() not in {"http", "https"}:
        return False
    if not parsed.hostname:
        return False
    if parsed.username is not None or parsed.password is not None:
        return False
    return not (parsed.query or parsed.fragment)


def _normalize_searxng_endpoint_key(base_url: str) -> str:
    cleaned = (base_url or "").strip()
    try:
        parsed = urlsplit(cleaned)
        host = (parsed.hostname or "").strip().lower().rstrip(".")
        port = parsed.port
    except ValueError:
        return "searxng:invalid"
    if not host:
        return "searxng:invalid"
    scheme = parsed.scheme.lower()
    if port is not None and not (
        (scheme == "http" and port == 80) or (scheme == "https" and port == 443)
    ):
        return f"searxng:{host}:{port}"
    return f"searxng:{host}"


def _normalize_named_endpoint_key(provider_name: str, base_url: str, default_base_url: str) -> str:
    cleaned = (base_url or "").strip().rstrip("/")
    default_clean = default_base_url.strip().rstrip("/")
    if not cleaned or cleaned.lower() == default_clean.lower():
        return provider_name
    try:
        parsed = urlsplit(cleaned)
        host = (parsed.hostname or "").strip().lower().rstrip(".")
    except ValueError:
        return provider_name
    if not host or host == (urlsplit(default_clean).hostname or "").lower():
        return provider_name
    return f"{provider_name}:{host}"


def _extract_exa_snippet(item: dict[str, Any]) -> str:
    for field_name in ("summary", "text"):
        raw = item.get(field_name)
        if isinstance(raw, str) and raw.strip():
            return raw.strip()
    highlights = item.get("highlights")
    if isinstance(highlights, list):
        for entry in highlights:
            if isinstance(entry, str) and entry.strip():
                return entry.strip()
    return ""


class NoOpGroundedResourceDiscoveryAdapter(GroundedResourceDiscoveryPort):
    """Offline/test/disabled adapter that never performs outbound search calls."""

    async def discover_for_milestone(
        self,
        *,
        goal_title: str,
        milestone_title: str,
        concepts: Sequence[str],
        limit: int = 6,
    ) -> list[LearningResource]:
        del goal_title, milestone_title, concepts, limit
        return []


class _BaseGroundedResourceDiscoveryAdapter(GroundedResourceDiscoveryPort):
    """Shared cache, circuit-breaker, bulkhead, SSRF verification, and telemetry base adapter."""

    provider_name: str = "grounded"

    # Hits without a real title (Gemini grounding chunks) cannot be ranked by their text.
    _rank_hits = True
    _require_term_match = False

    def __init__(
        self,
        *,
        endpoint_key: str,
        timeout_seconds: float = 10.0,
        url_probe_timeout_seconds: float = 4.0,
        cache_ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS,
        max_memory_cache_entries: int = DEFAULT_MAX_MEMORY_CACHE_ENTRIES,
        redis_client: Any | None = None,
        redis_url: str | None = None,
        url_fetcher: SafeUrlFetcher | None = None,
        memory_cache: _BoundedTTLCache | None = None,
        bulkhead_max_concurrency: int | None = None,
        circuit_failure_threshold: int | None = None,
        circuit_open_seconds: float | None = None,
        clock_fn: Callable[[], float] | None = None,
        telemetry_callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        settings = get_settings()
        self._endpoint_key = (endpoint_key or "").strip() or self.provider_name
        self._timeout_seconds = max(0.05, float(timeout_seconds))
        self._url_probe_timeout_seconds = max(0.1, float(url_probe_timeout_seconds))
        self._cache_ttl_seconds = max(60, int(cache_ttl_seconds))
        self._redis_client = redis_client
        self._redis_url = (redis_url or "").strip() or None
        self._redis_failed = False
        self._redis_lock = asyncio.Lock()
        if memory_cache is not None:
            self._memory_cache = memory_cache
        elif max_memory_cache_entries != DEFAULT_MAX_MEMORY_CACHE_ENTRIES:
            self._memory_cache = _BoundedTTLCache(max_entries=max_memory_cache_entries)
        else:
            self._memory_cache = _SHARED_MEMORY_CACHE
        self._url_fetcher = url_fetcher or SafeUrlFetcher(
            timeout_seconds=self._url_probe_timeout_seconds,
            max_redirects=3,
        )
        self._bulkhead_max_concurrency = (
            max(1, int(bulkhead_max_concurrency)) if bulkhead_max_concurrency is not None else None
        )
        self._circuit_failure_threshold = max(
            1,
            int(
                circuit_failure_threshold
                if circuit_failure_threshold is not None
                else getattr(settings, "ai_grounded_circuit_failure_threshold", 3)
            ),
        )
        self._circuit_open_seconds = max(
            0.05,
            float(
                circuit_open_seconds
                if circuit_open_seconds is not None
                else getattr(settings, "ai_grounded_circuit_open_seconds", 60)
            ),
        )
        self._clock_fn: Callable[[], float] = clock_fn or time.monotonic
        self._telemetry_callback = telemetry_callback
        self.last_telemetry: dict[str, Any] = {}

    @property
    def endpoint_key(self) -> str:
        """Normalized upstream endpoint key used for bulkhead and circuit breaker registries."""
        return self._endpoint_key

    def clear_memory_cache(self) -> None:
        """Clear in-memory fallback cache (primarily for unit tests)."""
        self._memory_cache.clear()

    def _emit_telemetry(
        self,
        payload: dict[str, Any],
        *,
        callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        enriched = {"provider": self.provider_name, **payload}
        self.last_telemetry = dict(enriched)
        for cb in (self._telemetry_callback, callback):
            if cb is not None:
                try:
                    cb(dict(enriched))
                except Exception:
                    pass

    async def _get_redis_client(self) -> Any | None:
        if self._redis_client is not None:
            return self._redis_client
        if self._redis_failed or not self._redis_url:
            return None

        loop = asyncio.get_running_loop()
        with _SHARED_REDIS_LOCK:
            loop_clients = _SHARED_REDIS_CLIENTS.get(loop)
            if loop_clients is not None and self._redis_url in loop_clients:
                self._redis_client = loop_clients[self._redis_url]
                return self._redis_client

        async with self._redis_lock:
            if self._redis_client is not None:
                return self._redis_client
            if self._redis_failed:
                return None
            with _SHARED_REDIS_LOCK:
                loop_clients = _SHARED_REDIS_CLIENTS.get(loop)
                if loop_clients is not None and self._redis_url in loop_clients:
                    self._redis_client = loop_clients[self._redis_url]
                    return self._redis_client
            try:
                import redis.asyncio as aioredis

                client = aioredis.from_url(
                    self._redis_url,
                    decode_responses=True,
                    socket_connect_timeout=1.5,
                    socket_timeout=2.0,
                )
                await client.ping()
                with _SHARED_REDIS_LOCK:
                    loop_clients = _SHARED_REDIS_CLIENTS.get(loop)
                    if loop_clients is None:
                        loop_clients = {}
                        _SHARED_REDIS_CLIENTS[loop] = loop_clients
                    loop_clients[self._redis_url] = client
                self._redis_client = client
                return self._redis_client
            except Exception as exc:
                self._redis_failed = True
                logger.warning(
                    "grounded_resource_redis_connect_failed",
                    error_type=type(exc).__name__,
                )
                return None

    async def _get_cached(self, cache_key: str) -> list[LearningResource] | None:
        redis_client = await self._get_redis_client()
        if redis_client is not None:
            try:
                raw = await redis_client.get(cache_key)
                if raw is not None:
                    return _deserialize_resources(raw)
            except Exception as exc:
                logger.warning(
                    "grounded_resource_redis_get_failed",
                    error_type=type(exc).__name__,
                )
        return self._memory_cache.get(cache_key)

    async def _set_cached(self, cache_key: str, resources: Sequence[LearningResource]) -> None:
        self._memory_cache.set(cache_key, resources, ttl_seconds=float(self._cache_ttl_seconds))
        redis_client = await self._get_redis_client()
        if redis_client is not None:
            try:
                await redis_client.set(
                    cache_key,
                    _serialize_resources(resources),
                    ex=self._cache_ttl_seconds,
                )
            except Exception as exc:
                logger.warning(
                    "grounded_resource_redis_set_failed",
                    error_type=type(exc).__name__,
                )

    async def _resolve_grounding_redirect(self, uri: str) -> str | None:
        """Safely follow vertex/google grounding redirect hops using SafeUrlFetcher IP pinning."""
        current = uri.strip()
        timeout = httpx.Timeout(self._url_probe_timeout_seconds)
        max_hops = 4
        transport = getattr(self._url_fetcher, "_transport", None)
        try:
            async with httpx.AsyncClient(
                timeout=timeout,
                follow_redirects=False,
                trust_env=False,
                verify=True,
                transport=transport,
            ) as client:
                for _ in range(max_hops):
                    if not is_safe_grounded_url(current):
                        return None
                    destination = await self._url_fetcher._resolve_and_pin_destination(current)
                    headers = {
                        "User-Agent": "FocusFlow-ResourceCheck/1.0",
                        "Host": destination.host_header,
                    }
                    extensions = (
                        {"sni_hostname": destination.sni_hostname}
                        if destination.sni_hostname is not None
                        else None
                    )
                    resp = await client.head(
                        destination.pinned_url,
                        headers=headers,
                        extensions=extensions,
                    )
                    status_code = resp.status_code
                    location = resp.headers.get("location")
                    if status_code == 405:
                        async with client.stream(
                            "GET",
                            destination.pinned_url,
                            headers={**headers, "Range": "bytes=0-0"},
                            extensions=extensions,
                        ) as stream_resp:
                            status_code = stream_resp.status_code
                            location = stream_resp.headers.get("location")
                    if status_code in {301, 302, 303, 307, 308}:
                        if not location:
                            return None
                        current = urljoin(current, location).strip()
                        if not _is_grounding_redirect_url(current):
                            return current if is_safe_grounded_url(current) else None
                        continue
                    return None if _is_grounding_redirect_url(current) else current
        except (
            TimeoutError,
            UnsafeUrlError,
            httpx.HTTPError,
            ValueError,
            OSError,
        ):
            return None
        return None

    async def _verify_candidate(
        self,
        *,
        raw_uri: str,
        raw_title: str,
        milestone_title: str,
        raw_snippet: str = "",
    ) -> LearningResource | None:
        if not is_safe_grounded_url(raw_uri):
            return None

        final_url = raw_uri.strip()
        if _is_grounding_redirect_url(final_url):
            resolved = await self._resolve_grounding_redirect(final_url)
            if not resolved:
                return None
            final_url = resolved

        if not is_safe_grounded_url(final_url) or _is_grounding_redirect_url(final_url):
            return None

        try:
            reachable = await asyncio.wait_for(
                self._url_fetcher.probe_reachable(
                    final_url,
                    url_validator=is_safe_grounded_url,
                    user_agent="FocusFlow-ResourceCheck/1.0",
                ),
                timeout=self._url_probe_timeout_seconds + 0.5,
            )
        except asyncio.CancelledError:
            raise
        except Exception:
            return None

        if not reachable:
            return None

        parsed = urlsplit(final_url)
        hostname = (parsed.hostname or "").strip().lower().rstrip(".")
        if not hostname:
            return None

        canonical_url = canonicalize_resource_url(final_url)
        resource_id = _build_grounded_resource_id(canonical_url)
        clean_title = (raw_title or "").strip() or hostname
        clean_snippet = " ".join((raw_snippet or "").split())
        description = (
            clean_snippet[:220]
            if clean_snippet
            else f"Tài liệu học tập đã xác thực từ tìm kiếm cho: {(milestone_title or '').strip()[:120]}"
        )
        return LearningResource(
            resource_id=resource_id,
            title=clean_title[:255],
            url=final_url,
            type=_infer_resource_type(final_url, clean_title),
            description=description,
            domain=hostname,
            concept_id="",
        )

    async def _verify_until_enough(
        self,
        candidates: Sequence[tuple[str, str, str]],
        *,
        milestone_title: str,
        enough: int,
    ) -> list[LearningResource | None]:
        """Probe links in parallel, keeping rank order; one slow site must not cost the others."""
        tasks = [
            asyncio.create_task(
                self._verify_candidate(
                    raw_uri=uri,
                    raw_title=title,
                    milestone_title=milestone_title,
                    raw_snippet=snippet,
                )
            )
            for uri, title, snippet in candidates
        ]
        loop = asyncio.get_running_loop()
        deadline = loop.time() + _PROBE_WINDOW_SECONDS
        pending: set[asyncio.Task[LearningResource | None]] = set(tasks)

        def _verified() -> int:
            return sum(
                1 for t in tasks if t.done() and not t.cancelled() and t.result() is not None
            )

        try:
            while pending and _verified() < enough:
                remaining = deadline - loop.time()
                # Past the window, wait on only while there is nothing to show at all.
                if remaining <= 0 and _verified() > 0:
                    break
                _, pending = await asyncio.wait(
                    pending,
                    timeout=max(remaining, 0.0) or None,
                    return_when=asyncio.FIRST_COMPLETED,
                )
            return [t.result() if t.done() else None for t in tasks]
        finally:
            for task in pending:
                task.cancel()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)

    async def _fetch_raw_candidates(
        self,
        *,
        goal_title: str,
        milestone_title: str,
        concepts: Sequence[str],
        limit: int,
        timeout_seconds: float,
    ) -> list[tuple[str, str, str]]:
        """Provider-specific search call returning ``(url, title, snippet)`` tuples."""
        del goal_title, milestone_title, concepts, limit, timeout_seconds
        raise NotImplementedError

    async def discover_for_milestone(
        self,
        *,
        goal_title: str,
        milestone_title: str,
        concepts: Sequence[str],
        limit: int = 6,
        timeout_seconds: float | None = None,
        telemetry_callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> list[LearningResource]:
        clamped_limit = max(1, min(12, int(limit)))
        clean_milestone = (milestone_title or "").strip()
        clean_concepts = [str(c).strip() for c in concepts if str(c).strip()]
        if not clean_milestone and not clean_concepts:
            return []

        t_start = time.perf_counter()
        cache_key = _compute_grounded_cache_key(clean_milestone, clean_concepts)
        cached = await self._get_cached(cache_key)
        if cached is not None:
            cb_snap = get_grounded_circuit_breaker_state(self._endpoint_key)
            self._emit_telemetry(
                {
                    "endpoint_key": self._endpoint_key,
                    "cache_hit": True,
                    "circuit_state": cb_snap["state"],
                    "tier2_latency_ms": round((time.perf_counter() - t_start) * 1000.0, 2),
                    "queue_wait_ms": 0.0,
                    "url_probe_count": 0,
                    "verified_count": min(len(cached), clamped_limit),
                    "failure_category": None,
                },
                callback=telemetry_callback,
            )
            return cached[:clamped_limit]

        allowed, is_half_open_probe, cb_state = _try_acquire_circuit_slot(
            self._endpoint_key,
            open_seconds=self._circuit_open_seconds,
            now=self._clock_fn(),
        )
        if not allowed:
            self._emit_telemetry(
                {
                    "endpoint_key": self._endpoint_key,
                    "cache_hit": False,
                    "circuit_state": cb_state,
                    "tier2_latency_ms": 0.0,
                    "queue_wait_ms": 0.0,
                    "url_probe_count": 0,
                    "verified_count": 0,
                    "failure_category": "GROUNDED_CIRCUIT_OPEN",
                },
                callback=telemetry_callback,
            )
            logger.warning(
                "grounded_resource_discovery_circuit_open",
                provider=self.provider_name,
                endpoint_key=self._endpoint_key,
                circuit_state=cb_state,
                failure_category="GROUNDED_CIRCUIT_OPEN",
            )
            return []

        effective_timeout = (
            max(0.05, min(self._timeout_seconds, float(timeout_seconds)))
            if timeout_seconds is not None
            else self._timeout_seconds
        )
        queue_wait_ms = 0.0
        try:
            async with acquire_gateway_slot(
                self._endpoint_key,
                max_concurrency=self._bulkhead_max_concurrency,
                timeout_seconds=effective_timeout,
            ) as sem_wait_ms:
                queue_wait_ms = sem_wait_ms
                remaining_after_queue = effective_timeout - (queue_wait_ms / 1000.0)
                if remaining_after_queue <= 0:
                    raise LocalQueueTimeoutError(
                        f"Grounded discovery exhausted timeout waiting in local queue "
                        f"({effective_timeout:.2f}s, endpoint={self._endpoint_key})"
                    )
                raw_candidates = await self._fetch_raw_candidates(
                    goal_title=goal_title,
                    milestone_title=clean_milestone,
                    concepts=clean_concepts,
                    limit=clamped_limit,
                    timeout_seconds=remaining_after_queue,
                )
        except asyncio.CancelledError:
            _release_circuit_probe_without_failure(
                self._endpoint_key,
                is_half_open_probe=is_half_open_probe,
            )
            cb_snap = get_grounded_circuit_breaker_state(self._endpoint_key)
            self._emit_telemetry(
                {
                    "endpoint_key": self._endpoint_key,
                    "cache_hit": False,
                    "circuit_state": cb_snap["state"],
                    "tier2_latency_ms": round((time.perf_counter() - t_start) * 1000.0, 2),
                    "queue_wait_ms": round(queue_wait_ms, 2),
                    "url_probe_count": 0,
                    "verified_count": 0,
                    "failure_category": "CANCELLED",
                },
                callback=telemetry_callback,
            )
            raise
        except LocalQueueTimeoutError:
            _release_circuit_probe_without_failure(
                self._endpoint_key,
                is_half_open_probe=is_half_open_probe,
            )
            cb_snap = get_grounded_circuit_breaker_state(self._endpoint_key)
            self._emit_telemetry(
                {
                    "endpoint_key": self._endpoint_key,
                    "cache_hit": False,
                    "circuit_state": cb_snap["state"],
                    "tier2_latency_ms": round((time.perf_counter() - t_start) * 1000.0, 2),
                    "queue_wait_ms": round(queue_wait_ms, 2),
                    "url_probe_count": 0,
                    "verified_count": 0,
                    "failure_category": "LOCAL_QUEUE_TIMEOUT",
                },
                callback=telemetry_callback,
            )
            logger.warning(
                "grounded_resource_discovery_queue_timeout",
                provider=self.provider_name,
                endpoint_key=self._endpoint_key,
                timeout_seconds=effective_timeout,
                failure_category="LOCAL_QUEUE_TIMEOUT",
            )
            return []
        except (TimeoutError, httpx.TimeoutException):
            next_state = _record_circuit_provider_failure(
                self._endpoint_key,
                failure_threshold=self._circuit_failure_threshold,
                now=self._clock_fn(),
            )
            self._emit_telemetry(
                {
                    "endpoint_key": self._endpoint_key,
                    "cache_hit": False,
                    "circuit_state": next_state,
                    "tier2_latency_ms": round((time.perf_counter() - t_start) * 1000.0, 2),
                    "queue_wait_ms": round(queue_wait_ms, 2),
                    "url_probe_count": 0,
                    "verified_count": 0,
                    "failure_category": "UPSTREAM_REQUEST_TIMEOUT",
                },
                callback=telemetry_callback,
            )
            logger.warning(
                "grounded_resource_discovery_timeout",
                provider=self.provider_name,
                endpoint_key=self._endpoint_key,
                timeout_seconds=effective_timeout,
                circuit_state=next_state,
                failure_category="UPSTREAM_REQUEST_TIMEOUT",
            )
            return []
        except Exception as exc:
            next_state = _record_circuit_provider_failure(
                self._endpoint_key,
                failure_threshold=self._circuit_failure_threshold,
                now=self._clock_fn(),
            )
            failure_category = _classify_provider_failure(exc)
            self._emit_telemetry(
                {
                    "endpoint_key": self._endpoint_key,
                    "cache_hit": False,
                    "circuit_state": next_state,
                    "tier2_latency_ms": round((time.perf_counter() - t_start) * 1000.0, 2),
                    "queue_wait_ms": round(queue_wait_ms, 2),
                    "url_probe_count": 0,
                    "verified_count": 0,
                    "failure_category": failure_category,
                },
                callback=telemetry_callback,
            )
            logger.warning(
                "grounded_resource_discovery_failed",
                provider=self.provider_name,
                endpoint_key=self._endpoint_key,
                error_type=type(exc).__name__,
                circuit_state=next_state,
                failure_category=failure_category,
            )
            return []

        _record_circuit_success(self._endpoint_key)

        if not raw_candidates:
            self._emit_telemetry(
                {
                    "endpoint_key": self._endpoint_key,
                    "cache_hit": False,
                    "circuit_state": "CLOSED",
                    "tier2_latency_ms": round((time.perf_counter() - t_start) * 1000.0, 2),
                    "queue_wait_ms": round(queue_wait_ms, 2),
                    "url_probe_count": 0,
                    "verified_count": 0,
                    "failure_category": None,
                },
                callback=telemetry_callback,
            )
            return []

        if self._rank_hits:
            raw_candidates = rank_learning_hits(
                raw_candidates,
                milestone_title=clean_milestone,
                concepts=clean_concepts,
                require_match=self._require_term_match,
            )

        # Bound outbound verification probes to avoid excessive fan-out
        probe_candidates = raw_candidates[: max(clamped_limit * 2, 10)]
        verified_maybe = await self._verify_until_enough(
            probe_candidates, milestone_title=clean_milestone, enough=clamped_limit
        )

        deduped: list[LearningResource] = []
        seen_ids: set[str] = set()
        seen_urls: set[str] = set()
        for item in verified_maybe:
            if item is None:
                continue
            canon = canonicalize_resource_url(item.url)
            if item.resource_id in seen_ids or canon in seen_urls:
                continue
            seen_ids.add(item.resource_id)
            seen_urls.add(canon)
            deduped.append(item)

        # No negative caching: only persist non-empty verified resources
        if deduped:
            await self._set_cached(cache_key, deduped)

        self._emit_telemetry(
            {
                "endpoint_key": self._endpoint_key,
                "cache_hit": False,
                "circuit_state": "CLOSED",
                "tier2_latency_ms": round((time.perf_counter() - t_start) * 1000.0, 2),
                "queue_wait_ms": round(queue_wait_ms, 2),
                "url_probe_count": len(probe_candidates),
                "verified_count": len(deduped),
                "failure_category": None,
            },
            callback=telemetry_callback,
        )
        return deduped[:clamped_limit]


class TavilyGroundedResourceDiscoveryAdapter(_BaseGroundedResourceDiscoveryAdapter):
    """Tier 2 grounded resource discovery via Tavily Search REST API + SafeUrlFetcher."""

    provider_name = "tavily"

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = DEFAULT_TAVILY_BASE_URL,
        timeout_seconds: float = 10.0,
        url_probe_timeout_seconds: float = 4.0,
        cache_ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS,
        max_memory_cache_entries: int = DEFAULT_MAX_MEMORY_CACHE_ENTRIES,
        redis_client: Any | None = None,
        redis_url: str | None = None,
        url_fetcher: SafeUrlFetcher | None = None,
        http_transport: httpx.AsyncBaseTransport | None = None,
        memory_cache: _BoundedTTLCache | None = None,
        bulkhead_max_concurrency: int | None = None,
        circuit_failure_threshold: int | None = None,
        circuit_open_seconds: float | None = None,
        clock_fn: Callable[[], float] | None = None,
        telemetry_callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self._api_key = (api_key or "").strip()
        self._base_url = (base_url or DEFAULT_TAVILY_BASE_URL).strip().rstrip("/")
        self._http_transport = http_transport
        super().__init__(
            endpoint_key=_normalize_named_endpoint_key(
                "tavily", self._base_url, DEFAULT_TAVILY_BASE_URL
            ),
            timeout_seconds=timeout_seconds,
            url_probe_timeout_seconds=url_probe_timeout_seconds,
            cache_ttl_seconds=cache_ttl_seconds,
            max_memory_cache_entries=max_memory_cache_entries,
            redis_client=redis_client,
            redis_url=redis_url,
            url_fetcher=url_fetcher,
            memory_cache=memory_cache,
            bulkhead_max_concurrency=bulkhead_max_concurrency,
            circuit_failure_threshold=circuit_failure_threshold,
            circuit_open_seconds=circuit_open_seconds,
            clock_fn=clock_fn,
            telemetry_callback=telemetry_callback,
        )

    async def _fetch_raw_candidates(
        self,
        *,
        goal_title: str,
        milestone_title: str,
        concepts: Sequence[str],
        limit: int,
        timeout_seconds: float,
    ) -> list[tuple[str, str, str]]:
        if not self._api_key:
            return []
        query = _build_search_query(
            goal_title=goal_title,
            milestone_title=milestone_title,
            concepts=concepts,
        )
        if not query:
            return []
        body = {
            "query": query,
            "search_depth": "basic",
            "max_results": min(max(limit * 2, 8), 15),
            "include_answer": False,
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "FocusFlow-ResourceDiscovery/1.0",
        }
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds),
            follow_redirects=False,
            trust_env=False,
            transport=self._http_transport,
        ) as client:
            response = await asyncio.wait_for(
                client.post(f"{self._base_url}/search", json=body, headers=headers),
                timeout=timeout_seconds,
            )
            response.raise_for_status()
            payload = response.json()

        if not isinstance(payload, dict):
            return []
        raw_results = payload.get("results")
        if not isinstance(raw_results, list):
            return []

        extracted: list[tuple[str, str, str]] = []
        seen_urls: set[str] = set()
        for item in raw_results:
            if not isinstance(item, dict):
                continue
            url = str(item.get("url") or "").strip()
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            title = str(item.get("title") or "").strip()
            snippet = str(item.get("content") or "").strip()
            extracted.append((url, title, snippet))
        return extracted


class ExaGroundedResourceDiscoveryAdapter(_BaseGroundedResourceDiscoveryAdapter):
    """Tier 2 grounded resource discovery via Exa Search REST API + SafeUrlFetcher."""

    provider_name = "exa"

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = DEFAULT_EXA_BASE_URL,
        timeout_seconds: float = 10.0,
        url_probe_timeout_seconds: float = 4.0,
        cache_ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS,
        max_memory_cache_entries: int = DEFAULT_MAX_MEMORY_CACHE_ENTRIES,
        redis_client: Any | None = None,
        redis_url: str | None = None,
        url_fetcher: SafeUrlFetcher | None = None,
        http_transport: httpx.AsyncBaseTransport | None = None,
        memory_cache: _BoundedTTLCache | None = None,
        bulkhead_max_concurrency: int | None = None,
        circuit_failure_threshold: int | None = None,
        circuit_open_seconds: float | None = None,
        clock_fn: Callable[[], float] | None = None,
        telemetry_callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self._api_key = (api_key or "").strip()
        self._base_url = (base_url or DEFAULT_EXA_BASE_URL).strip().rstrip("/")
        self._http_transport = http_transport
        super().__init__(
            endpoint_key=_normalize_named_endpoint_key("exa", self._base_url, DEFAULT_EXA_BASE_URL),
            timeout_seconds=timeout_seconds,
            url_probe_timeout_seconds=url_probe_timeout_seconds,
            cache_ttl_seconds=cache_ttl_seconds,
            max_memory_cache_entries=max_memory_cache_entries,
            redis_client=redis_client,
            redis_url=redis_url,
            url_fetcher=url_fetcher,
            memory_cache=memory_cache,
            bulkhead_max_concurrency=bulkhead_max_concurrency,
            circuit_failure_threshold=circuit_failure_threshold,
            circuit_open_seconds=circuit_open_seconds,
            clock_fn=clock_fn,
            telemetry_callback=telemetry_callback,
        )

    async def _fetch_raw_candidates(
        self,
        *,
        goal_title: str,
        milestone_title: str,
        concepts: Sequence[str],
        limit: int,
        timeout_seconds: float,
    ) -> list[tuple[str, str, str]]:
        if not self._api_key:
            return []
        query = _build_search_query(
            goal_title=goal_title,
            milestone_title=milestone_title,
            concepts=concepts,
        )
        if not query:
            return []
        body = {
            "query": query,
            "numResults": min(max(limit * 2, 8), 15),
            "type": "auto",
        }
        headers = {
            "x-api-key": self._api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "FocusFlow-ResourceDiscovery/1.0",
        }
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds),
            follow_redirects=False,
            trust_env=False,
            transport=self._http_transport,
        ) as client:
            response = await asyncio.wait_for(
                client.post(f"{self._base_url}/search", json=body, headers=headers),
                timeout=timeout_seconds,
            )
            response.raise_for_status()
            payload = response.json()

        if not isinstance(payload, dict):
            return []
        raw_results = payload.get("results")
        if not isinstance(raw_results, list):
            return []

        extracted: list[tuple[str, str, str]] = []
        seen_urls: set[str] = set()
        for item in raw_results:
            if not isinstance(item, dict):
                continue
            url = str(item.get("url") or "").strip()
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            title = str(item.get("title") or "").strip()
            snippet = _extract_exa_snippet(item)
            extracted.append((url, title, snippet))
        return extracted


class SearXNGGroundedResourceDiscoveryAdapter(_BaseGroundedResourceDiscoveryAdapter):
    """Tier 2 grounded resource discovery via SearXNG JSON API + SafeUrlFetcher."""

    provider_name = "searxng"
    _require_term_match = True

    def __init__(
        self,
        *,
        base_url: str,
        timeout_seconds: float = 10.0,
        url_probe_timeout_seconds: float = 4.0,
        cache_ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS,
        max_memory_cache_entries: int = DEFAULT_MAX_MEMORY_CACHE_ENTRIES,
        redis_client: Any | None = None,
        redis_url: str | None = None,
        url_fetcher: SafeUrlFetcher | None = None,
        http_transport: httpx.AsyncBaseTransport | None = None,
        memory_cache: _BoundedTTLCache | None = None,
        bulkhead_max_concurrency: int | None = None,
        circuit_failure_threshold: int | None = None,
        circuit_open_seconds: float | None = None,
        clock_fn: Callable[[], float] | None = None,
        telemetry_callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self._base_url = (base_url or "").strip().rstrip("/")
        self._base_url_valid = _is_valid_searxng_base_url(self._base_url)
        self._http_transport = http_transport
        super().__init__(
            endpoint_key=_normalize_searxng_endpoint_key(self._base_url),
            timeout_seconds=timeout_seconds,
            url_probe_timeout_seconds=url_probe_timeout_seconds,
            cache_ttl_seconds=cache_ttl_seconds,
            max_memory_cache_entries=max_memory_cache_entries,
            redis_client=redis_client,
            redis_url=redis_url,
            url_fetcher=url_fetcher,
            memory_cache=memory_cache,
            bulkhead_max_concurrency=bulkhead_max_concurrency,
            circuit_failure_threshold=circuit_failure_threshold,
            circuit_open_seconds=circuit_open_seconds,
            clock_fn=clock_fn,
            telemetry_callback=telemetry_callback,
        )

    async def _fetch_raw_candidates(
        self,
        *,
        goal_title: str,
        milestone_title: str,
        concepts: Sequence[str],
        limit: int,
        timeout_seconds: float,
    ) -> list[tuple[str, str, str]]:
        del limit  # one SearXNG page is ranked as a whole
        if not self._base_url_valid:
            return []
        query = _build_search_query(
            goal_title=goal_title,
            milestone_title=milestone_title,
            concepts=concepts,
        )
        if not query:
            return []
        resolved_base_url = _rewrite_docker_localhost(self._base_url).rstrip("/")
        params = {
            "q": query,
            "format": "json",
            "categories": "general",
            "language": "all",
        }
        headers = {
            "Accept": "application/json",
            "User-Agent": "FocusFlow-ResourceDiscovery/1.0",
        }
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds),
            follow_redirects=False,
            trust_env=False,
            transport=self._http_transport,
        ) as client:
            response = await asyncio.wait_for(
                client.get(f"{resolved_base_url}/search", params=params, headers=headers),
                timeout=timeout_seconds,
            )
            response.raise_for_status()
            payload = response.json()

        if not isinstance(payload, dict):
            return []
        raw_results = payload.get("results")
        if not isinstance(raw_results, list):
            return []

        extracted: list[tuple[str, str, str]] = []
        seen_urls: set[str] = set()
        for item in raw_results:
            if not isinstance(item, dict):
                continue
            url = str(item.get("url") or "").strip()
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            title = str(item.get("title") or "").strip()
            snippet = str(item.get("content") or "").strip()
            extracted.append((url, title, snippet))
        return extracted


class GeminiGroundedResourceDiscoveryAdapter(_BaseGroundedResourceDiscoveryAdapter):
    """Tier 2 grounded resource discovery via Gemini native Google Search + SafeUrlFetcher."""

    provider_name = "gemini"
    _rank_hits = False

    def __init__(
        self,
        *,
        api_key: str = "",
        base_url: str = "",
        model_name: str = DEFAULT_GROUNDED_MODEL,
        timeout_seconds: float = 10.0,
        url_probe_timeout_seconds: float = 4.0,
        cache_ttl_seconds: int = DEFAULT_CACHE_TTL_SECONDS,
        max_memory_cache_entries: int = DEFAULT_MAX_MEMORY_CACHE_ENTRIES,
        redis_client: Any | None = None,
        redis_url: str | None = None,
        genai_client: Any | None = None,
        url_fetcher: SafeUrlFetcher | None = None,
        memory_cache: _BoundedTTLCache | None = None,
        bulkhead_max_concurrency: int | None = None,
        circuit_failure_threshold: int | None = None,
        circuit_open_seconds: float | None = None,
        clock_fn: Callable[[], float] | None = None,
        telemetry_callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self._api_key = (api_key or "").strip()
        self._base_url = (base_url or "").strip()
        self._model_name = (model_name or DEFAULT_GROUNDED_MODEL).strip()
        self._genai_client = genai_client
        super().__init__(
            endpoint_key=normalize_gateway_endpoint_key(self._base_url, "gemini"),
            timeout_seconds=timeout_seconds,
            url_probe_timeout_seconds=url_probe_timeout_seconds,
            cache_ttl_seconds=cache_ttl_seconds,
            max_memory_cache_entries=max_memory_cache_entries,
            redis_client=redis_client,
            redis_url=redis_url,
            url_fetcher=url_fetcher,
            memory_cache=memory_cache,
            bulkhead_max_concurrency=bulkhead_max_concurrency,
            circuit_failure_threshold=circuit_failure_threshold,
            circuit_open_seconds=circuit_open_seconds,
            clock_fn=clock_fn,
            telemetry_callback=telemetry_callback,
        )

    def _get_genai_client(self) -> Any:
        if self._genai_client is not None:
            return self._genai_client

        from google import genai
        from google.genai import types

        resolved_base_url = _rewrite_docker_localhost(self._base_url)
        if resolved_base_url:
            http_opts = types.HttpOptions(
                base_url=resolved_base_url,
                api_version="v1beta",
                retry_options=types.HttpRetryOptions(attempts=1),
            )
            self._genai_client = genai.Client(
                api_key=self._api_key or "proxy-placeholder-key",
                http_options=http_opts,
            )
        else:
            self._genai_client = genai.Client(api_key=self._api_key)
        return self._genai_client

    @staticmethod
    def _extract_grounding_chunk_candidates(response: Any) -> list[tuple[str, str]]:
        """Extract (uri, title) EXCLUSIVELY from grounding_metadata.grounding_chunks."""
        candidates = getattr(response, "candidates", None) or []
        if not candidates:
            return []
        first_candidate = candidates[0]
        grounding_metadata = getattr(first_candidate, "grounding_metadata", None)
        if grounding_metadata is None:
            return []
        grounding_chunks = getattr(grounding_metadata, "grounding_chunks", None) or []
        extracted: list[tuple[str, str]] = []
        seen_raw_uris: set[str] = set()
        for chunk in grounding_chunks:
            web = getattr(chunk, "web", None)
            if web is None:
                continue
            uri = str(getattr(web, "uri", "") or "").strip()
            title = str(getattr(web, "title", "") or "").strip()
            if not uri or uri in seen_raw_uris:
                continue
            seen_raw_uris.add(uri)
            extracted.append((uri, title))
        return extracted

    async def _fetch_raw_candidates(
        self,
        *,
        goal_title: str,
        milestone_title: str,
        concepts: Sequence[str],
        limit: int,
        timeout_seconds: float,
    ) -> list[tuple[str, str, str]]:
        del limit
        from google.genai import types

        client = self._get_genai_client()
        concepts_str = ", ".join(concepts[:8]) if concepts else milestone_title
        prompt = (
            "Find authoritative, free, high-quality official documentation, tutorials, "
            "or reference guides for a learner studying the following milestone.\n"
            f"Learning goal: {(goal_title or '').strip()[:160]}\n"
            f"Milestone topic: {milestone_title[:180]}\n"
            f"Key concepts: {concepts_str[:240]}\n"
            "Prefer official documentation, reputable universities, and well-known technical "
            "or educational references. Summarize briefly what each source covers."
        )
        config = types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())],
            temperature=0.1,
            max_output_tokens=512,
        )
        response = await asyncio.wait_for(
            client.aio.models.generate_content(
                model=self._model_name,
                contents=prompt,
                config=config,
            ),
            timeout=timeout_seconds,
        )
        return [
            (uri, title, "") for uri, title in self._extract_grounding_chunk_candidates(response)
        ]


class ChainedGroundedResourceDiscoveryAdapter(GroundedResourceDiscoveryPort):
    """Ordered failover chain across Tier 2 grounded discovery providers."""

    def __init__(
        self,
        adapters: Sequence[GroundedResourceDiscoveryPort],
        *,
        timeout_seconds: float = 10.0,
        telemetry_callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self._adapters: tuple[GroundedResourceDiscoveryPort, ...] = tuple(adapters)
        self._timeout_seconds = max(0.05, float(timeout_seconds))
        self._telemetry_callback = telemetry_callback
        self.last_telemetry: dict[str, Any] = {}

    @property
    def adapters(self) -> tuple[GroundedResourceDiscoveryPort, ...]:
        """Ordered sequence of providers tried until one yields verified resources."""
        return self._adapters

    def _forward_telemetry(
        self,
        payload: dict[str, Any],
        *,
        callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        for cb in (self._telemetry_callback, callback):
            if cb is not None:
                try:
                    cb(dict(payload))
                except Exception:
                    pass

    async def discover_for_milestone(
        self,
        *,
        goal_title: str,
        milestone_title: str,
        concepts: Sequence[str],
        limit: int = 6,
        timeout_seconds: float | None = None,
        telemetry_callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> list[LearningResource]:
        if not self._adapters:
            return []

        clamped_limit = max(1, min(12, int(limit)))
        total_budget = (
            max(0.05, float(timeout_seconds))
            if timeout_seconds is not None
            else self._timeout_seconds
        )
        t_start = time.perf_counter()
        deadline = time.monotonic() + total_budget
        attempts: list[dict[str, Any]] = []
        selected_provider: str | None = None

        for idx, adapter in enumerate(self._adapters):
            remaining = deadline - time.monotonic()
            if remaining <= 0.02:
                break

            remaining_adapters = len(self._adapters) - idx
            if remaining_adapters == 1:
                adapter_timeout = max(0.05, remaining)
            else:
                adapter_timeout = max(
                    0.05,
                    min(remaining, max(remaining / remaining_adapters, remaining * 0.6)),
                )

            provider_label = str(
                getattr(adapter, "provider_name", None)
                or getattr(adapter, "endpoint_key", None)
                or type(adapter).__name__
            )
            endpoint_label = str(getattr(adapter, "endpoint_key", provider_label))

            emitted_by_child = False

            def _on_child_telemetry(
                meta: dict[str, Any],
                *,
                _provider: str = provider_label,
                _endpoint: str = endpoint_label,
            ) -> None:
                nonlocal emitted_by_child
                emitted_by_child = True
                enriched = {
                    "provider": _provider,
                    "endpoint_key": _endpoint,
                    **meta,
                }
                attempts.append(enriched)
                self._forward_telemetry(enriched, callback=telemetry_callback)

            try:
                sig_params = dict(inspect.signature(adapter.discover_for_milestone).parameters)
            except (TypeError, ValueError):
                sig_params = {}

            call_kwargs: dict[str, Any] = {
                "goal_title": goal_title,
                "milestone_title": milestone_title,
                "concepts": concepts,
                "limit": clamped_limit,
            }
            supports_timeout = "timeout_seconds" in sig_params
            supports_telemetry = "telemetry_callback" in sig_params
            if supports_timeout:
                call_kwargs["timeout_seconds"] = adapter_timeout
            if supports_telemetry:
                call_kwargs["telemetry_callback"] = _on_child_telemetry

            attempt_start = time.perf_counter()
            try:
                if supports_timeout:
                    results = await adapter.discover_for_milestone(**call_kwargs)
                else:
                    results = await asyncio.wait_for(
                        adapter.discover_for_milestone(**call_kwargs),
                        timeout=adapter_timeout,
                    )
            except asyncio.CancelledError:
                raise
            except (TimeoutError, httpx.TimeoutException):
                if not emitted_by_child:
                    _on_child_telemetry(
                        {
                            "cache_hit": False,
                            "circuit_state": "UNKNOWN",
                            "tier2_latency_ms": round(
                                (time.perf_counter() - attempt_start) * 1000.0, 2
                            ),
                            "queue_wait_ms": 0.0,
                            "url_probe_count": 0,
                            "verified_count": 0,
                            "failure_category": "UPSTREAM_REQUEST_TIMEOUT",
                        }
                    )
                continue
            except Exception as exc:
                failure_category = _classify_provider_failure(exc)
                logger.warning(
                    "grounded_resource_chain_provider_error",
                    provider=provider_label,
                    endpoint_key=endpoint_label,
                    error_type=type(exc).__name__,
                    failure_category=failure_category,
                )
                if not emitted_by_child:
                    _on_child_telemetry(
                        {
                            "cache_hit": False,
                            "circuit_state": "UNKNOWN",
                            "tier2_latency_ms": round(
                                (time.perf_counter() - attempt_start) * 1000.0, 2
                            ),
                            "queue_wait_ms": 0.0,
                            "url_probe_count": 0,
                            "verified_count": 0,
                            "failure_category": failure_category,
                        }
                    )
                continue

            if not emitted_by_child:
                _on_child_telemetry(
                    {
                        "cache_hit": False,
                        "circuit_state": "UNKNOWN",
                        "tier2_latency_ms": round(
                            (time.perf_counter() - attempt_start) * 1000.0, 2
                        ),
                        "queue_wait_ms": 0.0,
                        "url_probe_count": 0,
                        "verified_count": min(len(results), clamped_limit),
                        "failure_category": None,
                    }
                )

            if results:
                selected_provider = provider_label
                self.last_telemetry = {
                    "selected_provider": selected_provider,
                    "attempted_providers": [a.get("provider") for a in attempts],
                    "verified_count": min(len(results), clamped_limit),
                    "tier2_latency_ms": round((time.perf_counter() - t_start) * 1000.0, 2),
                    "attempts": attempts,
                }
                return list(results)[:clamped_limit]

        self.last_telemetry = {
            "selected_provider": selected_provider,
            "attempted_providers": [a.get("provider") for a in attempts],
            "verified_count": 0,
            "tier2_latency_ms": round((time.perf_counter() - t_start) * 1000.0, 2),
            "attempts": attempts,
        }
        return []


def _is_direct_google_ai_studio_url(base_url: str) -> bool:
    """Return True when base_url is empty or targets Google's official Gemini API host."""
    cleaned = (base_url or "").strip()
    if not cleaned:
        return True
    try:
        parsed = urlsplit(cleaned)
        port = parsed.port
    except ValueError:
        return False
    if parsed.username is not None or parsed.password is not None:
        return False
    if port not in (None, 443):
        return False
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    return parsed.scheme.lower() == "https" and host in _GOOGLE_AI_STUDIO_HOSTS


def build_grounded_resource_discovery_from_settings(
    *,
    redis_client: Any | None = None,
) -> GroundedResourceDiscoveryPort:
    """Create the configured Tier 2 grounded resource discovery adapter from Settings.

    Priority order: Exa -> Tavily -> SearXNG -> Gemini (direct Google AI Studio only).
    """
    settings = get_settings()
    env_name = str(getattr(settings, "environment", "") or "").strip().lower()
    llm_provider = str(getattr(settings, "llm_provider", "") or "").strip().lower()
    enabled = bool(getattr(settings, "ai_enable_grounded_resource_search", True))

    if env_name in {"test", "testing"} or not enabled:
        return NoOpGroundedResourceDiscoveryAdapter()

    per_query_timeout = getattr(settings, "ai_grounded_resource_per_query_timeout_seconds", None)
    timeout_seconds = float(
        per_query_timeout
        if per_query_timeout is not None
        else getattr(settings, "ai_grounded_resource_timeout_seconds", 3.5)
    )
    model_name = (
        str(getattr(settings, "ai_grounded_resource_model", "") or "").strip()
        or DEFAULT_GROUNDED_MODEL
    )
    cache_ttl_seconds = int(
        getattr(settings, "ai_grounded_cache_ttl_seconds", DEFAULT_CACHE_TTL_SECONDS)
    )
    circuit_failure_threshold = int(getattr(settings, "ai_grounded_circuit_failure_threshold", 3))
    circuit_open_seconds = float(getattr(settings, "ai_grounded_circuit_open_seconds", 60))
    redis_url = str(getattr(settings, "redis_url", "") or "").strip() or None

    common_kwargs: dict[str, Any] = {
        "timeout_seconds": timeout_seconds,
        "cache_ttl_seconds": cache_ttl_seconds,
        "redis_client": redis_client,
        "redis_url": redis_url,
        "circuit_failure_threshold": circuit_failure_threshold,
        "circuit_open_seconds": circuit_open_seconds,
    }

    providers: list[GroundedResourceDiscoveryPort] = []

    # 1. Exa (free neural/auto search credits)
    exa_key = (
        str(getattr(settings, "exa_api_key", "") or "").strip()
        or (os.getenv("EXA_API_KEY") or "").strip()
    )
    if exa_key:
        providers.append(
            ExaGroundedResourceDiscoveryAdapter(
                api_key=exa_key,
                **common_kwargs,
            )
        )

    # 2. Tavily (1,000 free searches/month)
    tavily_key = (
        str(getattr(settings, "tavily_api_key", "") or "").strip()
        or (os.getenv("TAVILY_API_KEY") or "").strip()
    )
    if tavily_key:
        providers.append(
            TavilyGroundedResourceDiscoveryAdapter(
                api_key=tavily_key,
                **common_kwargs,
            )
        )

    # 3. SearXNG (self-hosted / zero-cost meta-search)
    searxng_base_url = (
        str(getattr(settings, "searxng_base_url", "") or "").strip()
        or (os.getenv("SEARXNG_BASE_URL") or "").strip()
    )
    if searxng_base_url:
        if _is_valid_searxng_base_url(searxng_base_url):
            providers.append(
                SearXNGGroundedResourceDiscoveryAdapter(
                    base_url=searxng_base_url,
                    **common_kwargs,
                )
            )
        else:
            logger.warning(
                "grounded_resource_discovery_invalid_searxng_url",
                reason="searxng_base_url_must_be_http_or_https_origin",
            )

    # 4. Gemini Native Google Search Grounding (direct Google AI Studio key only; never custom proxy)
    gemini_key = str(getattr(settings, "gemini_api_key", "") or "").strip()
    embedding_key = str(getattr(settings, "embedding_api_key", "") or "").strip()
    embedding_provider = str(getattr(settings, "embedding_provider", "") or "").strip().lower()
    embedding_base_url = str(getattr(settings, "embedding_base_url", "") or "").strip()
    llm_key = str(getattr(settings, "llm_api_key", "") or "").strip()
    llm_base_url = str(getattr(settings, "llm_base_url", "") or "").strip()
    env_gemini_key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()

    resolved_gemini_key = ""
    if gemini_key:
        resolved_gemini_key = gemini_key
    elif env_gemini_key:
        resolved_gemini_key = env_gemini_key
    elif (
        embedding_key
        and embedding_provider in ("", "google_ai_studio", "gemini")
        and _is_direct_google_ai_studio_url(embedding_base_url)
    ):
        # Google AI Studio key directly supports native Google Search grounding
        resolved_gemini_key = embedding_key
    elif llm_provider == "gemini" and llm_key:
        if _is_direct_google_ai_studio_url(llm_base_url):
            resolved_gemini_key = llm_key
        else:
            logger.info(
                "grounded_resource_discovery_disabled_custom_proxy",
                reason="custom_llm_base_url_without_direct_gemini_api_key",
                llm_endpoint=normalize_gateway_endpoint_key(llm_base_url, llm_provider),
            )

    if resolved_gemini_key:
        providers.append(
            GeminiGroundedResourceDiscoveryAdapter(
                api_key=resolved_gemini_key,
                base_url="",
                model_name=model_name,
                **common_kwargs,
            )
        )

    if not providers:
        return NoOpGroundedResourceDiscoveryAdapter()
    if len(providers) == 1:
        return providers[0]
    return ChainedGroundedResourceDiscoveryAdapter(
        providers,
        timeout_seconds=timeout_seconds,
    )
