"""Tier 2 Gemini Native Google Search Grounding adapter for Task-only learning resource discovery."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import threading
import time
from collections import OrderedDict
from collections.abc import Sequence
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpx
import structlog

from src.planning.application.knowledge.safe_url_fetcher import SafeUrlFetcher, UnsafeUrlError
from src.planning.application.services.learning_resource_discovery import (
    GroundedResourceDiscoveryPort,
    canonicalize_resource_url,
)
from src.planning.domain.models.knowledge_concept import LearningResource
from src.shared_kernel.config import get_settings

logger = structlog.get_logger(__name__)

DEFAULT_GROUNDED_MODEL = "gemini-2.5-flash"
DEFAULT_CACHE_TTL_SECONDS = 86_400  # 24 hours
DEFAULT_MAX_MEMORY_CACHE_ENTRIES = 512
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
    return f"focusflow:grounded_resources:v1:{digest}"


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


class GeminiGroundedResourceDiscoveryAdapter(GroundedResourceDiscoveryPort):
    """Tier 2 grounded resource discovery via Gemini native Google Search + SafeUrlFetcher."""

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
    ) -> None:
        self._api_key = (api_key or "").strip()
        self._base_url = (base_url or "").strip()
        self._model_name = (model_name or DEFAULT_GROUNDED_MODEL).strip()
        self._timeout_seconds = max(0.5, float(timeout_seconds))
        self._url_probe_timeout_seconds = max(0.5, float(url_probe_timeout_seconds))
        self._cache_ttl_seconds = max(60, int(cache_ttl_seconds))
        self._redis_client = redis_client
        self._redis_url = (redis_url or "").strip() or None
        self._redis_failed = False
        self._redis_lock = asyncio.Lock()
        self._memory_cache = _BoundedTTLCache(max_entries=max_memory_cache_entries)
        self._genai_client = genai_client
        self._url_fetcher = url_fetcher or SafeUrlFetcher(
            timeout_seconds=self._url_probe_timeout_seconds,
            max_redirects=3,
        )

    def clear_memory_cache(self) -> None:
        """Clear in-memory fallback cache (primarily for unit tests)."""
        self._memory_cache.clear()

    async def _get_redis_client(self) -> Any | None:
        if self._redis_client is not None:
            return self._redis_client
        if self._redis_failed or not self._redis_url:
            return None
        async with self._redis_lock:
            if self._redis_client is not None:
                return self._redis_client
            if self._redis_failed:
                return None
            try:
                import redis.asyncio as aioredis

                client = aioredis.from_url(self._redis_url, decode_responses=True)
                await client.ping()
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
                api_key=self._api_key or "antigravity-proxy-key",
                http_options=http_opts,
            )
        else:
            self._genai_client = genai.Client(api_key=self._api_key)
        return self._genai_client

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
        return LearningResource(
            resource_id=resource_id,
            title=clean_title[:255],
            url=final_url,
            type=_infer_resource_type(final_url, clean_title),
            description=f"Tài liệu học tập đã xác thực từ tìm kiếm cho: {(milestone_title or '').strip()[:120]}",
            domain=hostname,
            concept_id="",
        )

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

    async def discover_for_milestone(
        self,
        *,
        goal_title: str,
        milestone_title: str,
        concepts: Sequence[str],
        limit: int = 6,
    ) -> list[LearningResource]:
        clamped_limit = max(1, min(12, int(limit)))
        clean_milestone = (milestone_title or "").strip()
        clean_concepts = [str(c).strip() for c in concepts if str(c).strip()]
        if not clean_milestone and not clean_concepts:
            return []

        cache_key = _compute_grounded_cache_key(clean_milestone, clean_concepts)
        cached = await self._get_cached(cache_key)
        if cached is not None:
            return cached[:clamped_limit]

        try:
            from google.genai import types

            client = self._get_genai_client()
            concepts_str = ", ".join(clean_concepts[:8]) if clean_concepts else clean_milestone
            prompt = (
                "Find authoritative, free, high-quality official documentation, tutorials, "
                "or reference guides for a learner studying the following milestone.\n"
                f"Learning goal: {(goal_title or '').strip()[:160]}\n"
                f"Milestone topic: {clean_milestone[:180]}\n"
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
                timeout=self._timeout_seconds,
            )
        except asyncio.CancelledError:
            raise
        except TimeoutError:
            logger.warning(
                "grounded_resource_discovery_timeout",
                timeout_seconds=self._timeout_seconds,
            )
            return []
        except Exception as exc:
            logger.warning(
                "grounded_resource_discovery_failed",
                error_type=type(exc).__name__,
            )
            return []

        raw_candidates = self._extract_grounding_chunk_candidates(response)
        if not raw_candidates:
            return []

        # Bound outbound verification probes to avoid excessive fan-out
        probe_candidates = raw_candidates[: max(clamped_limit * 2, 10)]
        verified_maybe = await asyncio.gather(
            *(
                self._verify_candidate(
                    raw_uri=uri,
                    raw_title=title,
                    milestone_title=clean_milestone,
                )
                for uri, title in probe_candidates
            )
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

        if deduped:
            await self._set_cached(cache_key, deduped)

        return deduped[:clamped_limit]


def build_grounded_resource_discovery_from_settings(
    *,
    redis_client: Any | None = None,
) -> GroundedResourceDiscoveryPort:
    """Create the configured Tier 2 grounded resource discovery adapter from Settings."""
    settings = get_settings()
    env_name = str(getattr(settings, "environment", "") or "").strip().lower()
    llm_provider = str(getattr(settings, "llm_provider", "") or "").strip().lower()
    enabled = bool(getattr(settings, "ai_enable_grounded_resource_search", True))

    if env_name in {"test", "testing"} or llm_provider in {"mock", "local_mock"} or not enabled:
        return NoOpGroundedResourceDiscoveryAdapter()

    gemini_key = str(getattr(settings, "gemini_api_key", "") or "").strip()
    embedding_key = str(getattr(settings, "embedding_api_key", "") or "").strip()
    llm_key = str(getattr(settings, "llm_api_key", "") or "").strip()
    llm_base_url = str(getattr(settings, "llm_base_url", "") or "").strip()
    env_gemini_key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()

    api_key = ""
    base_url = ""
    if gemini_key:
        api_key = gemini_key
    elif embedding_key:
        # Google AI Studio key directly supports native Google Search grounding
        api_key = embedding_key
    elif env_gemini_key:
        api_key = env_gemini_key
    elif llm_provider == "gemini" and llm_key:
        api_key = llm_key
        base_url = llm_base_url

    if not api_key:
        return NoOpGroundedResourceDiscoveryAdapter()

    timeout_seconds = float(getattr(settings, "ai_grounded_resource_timeout_seconds", 10.0))
    model_name = (
        str(getattr(settings, "ai_grounded_resource_model", "") or "").strip()
        or DEFAULT_GROUNDED_MODEL
    )
    redis_url = str(getattr(settings, "redis_url", "") or "").strip() or None

    return GeminiGroundedResourceDiscoveryAdapter(
        api_key=api_key,
        base_url=base_url,
        model_name=model_name,
        timeout_seconds=timeout_seconds,
        redis_client=redis_client,
        redis_url=redis_url,
    )
