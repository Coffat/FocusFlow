"""Unit tests for Workstream 3: Hybrid 2-Tier Task-Only Learning Resource Discovery."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest

from src.planning.application.knowledge.safe_url_fetcher import SafeUrlFetcher
from src.planning.application.services.learning_resource_discovery import (
    _CURATED_TOPIC_ENTRIES,
    GroundedResourceDiscoveryPort,
    canonicalize_resource_url,
    discover_curated_official_resources,
    match_task_fallback_resources,
    validate_official_resource_url,
)
from src.planning.application.services.milestone_scoped_decomposer import (
    MilestoneScopedTaskDecomposer,
)
from src.planning.domain.models.knowledge_concept import LearningResource
from src.planning.domain.models.milestone import Milestone, MilestoneStatus
from src.planning.infrastructure.adapters.grounded_resource_discovery import (
    DEFAULT_CACHE_TTL_SECONDS,
    ChainedGroundedResourceDiscoveryAdapter,
    ExaGroundedResourceDiscoveryAdapter,
    GeminiGroundedResourceDiscoveryAdapter,
    NoOpGroundedResourceDiscoveryAdapter,
    SearXNGGroundedResourceDiscoveryAdapter,
    TavilyGroundedResourceDiscoveryAdapter,
    build_grounded_resource_discovery_from_settings,
    clear_shared_grounded_memory_cache,
    clear_shared_grounded_redis_clients,
    get_grounded_circuit_breaker_state,
    is_safe_grounded_url,
    reset_grounded_circuit_breakers,
)
from src.planning.infrastructure.repositories.sqlalchemy_knowledge_base_repository import (
    VERIFIED_SEED_RESOURCES,
    InMemoryKnowledgeBaseRepository,
)
from src.planning.presentation.deps import get_grounded_resource_discovery
from src.shared_kernel.application.llm_port import LocalQueueTimeoutError
from src.shared_kernel.config import get_settings
from src.shared_kernel.infrastructure.external_ai.litellm_adapter import (
    acquire_gateway_slot,
    normalize_gateway_endpoint_key,
    reset_gateway_bulkheads,
)
from src.shared_kernel.infrastructure.sse.job_store import RedisSseJobStore
from tests.helpers.llm_stubs import StubLLMAdapter


@pytest.fixture(autouse=True)
def _reset_grounded_process_state() -> Any:
    reset_grounded_circuit_breakers()
    clear_shared_grounded_memory_cache()
    clear_shared_grounded_redis_clients()
    reset_gateway_bulkheads()
    yield
    reset_grounded_circuit_breakers()
    clear_shared_grounded_memory_cache()
    clear_shared_grounded_redis_clients()
    reset_gateway_bulkheads()


def _make_milestone(
    *,
    title: str,
    sequence_order: int = 1,
    required_concepts: tuple[str, ...] = (),
    unverified_concepts: tuple[str, ...] = (),
    learning_outcomes: tuple[str, ...] = (),
) -> Milestone:
    now = datetime(2026, 11, 1, 9, 0, tzinfo=UTC)
    return Milestone(
        id=uuid4(),
        roadmap_id=uuid4(),
        sequence_order=sequence_order,
        title=title,
        learning_outcomes=learning_outcomes or (f"Hoàn thành {title}",),
        completion_criteria="Đạt chuẩn kiểm thử",
        estimated_effort_minutes=120,
        required_concepts=required_concepts,
        unverified_concepts=unverified_concepts,
        status=MilestoneStatus.APPROVED,
        created_at=now,
        updated_at=now,
    )


class _SpyGroundedPort(GroundedResourceDiscoveryPort):
    def __init__(
        self,
        *,
        results: list[LearningResource] | None = None,
        delay_seconds: float = 0.0,
        raise_exc: Exception | None = None,
    ) -> None:
        self._results = list(results or [])
        self._delay_seconds = delay_seconds
        self._raise_exc = raise_exc
        self.calls: list[dict[str, Any]] = []
        self.active_calls = 0
        self.peak_concurrent_calls = 0

    async def discover_for_milestone(
        self,
        *,
        goal_title: str,
        milestone_title: str,
        concepts: Any,
        limit: int = 6,
    ) -> list[LearningResource]:
        self.calls.append(
            {
                "goal_title": goal_title,
                "milestone_title": milestone_title,
                "concepts": list(concepts),
                "limit": limit,
            }
        )
        self.active_calls += 1
        self.peak_concurrent_calls = max(self.peak_concurrent_calls, self.active_calls)
        try:
            if self._delay_seconds > 0:
                await asyncio.sleep(self._delay_seconds)
            if self._raise_exc is not None:
                raise self._raise_exc
            return self._results[:limit]
        finally:
            self.active_calls -= 1


class _FakeRedisCache:
    def __init__(self) -> None:
        self.store: dict[str, tuple[str, int | None]] = {}

    async def get(self, key: str) -> str | None:
        entry = self.store.get(key)
        return entry[0] if entry is not None else None

    async def set(self, key: str, value: str, ex: int | None = None) -> bool:
        self.store[key] = (value, ex)
        return True


def _make_fake_genai_response(
    *,
    text: str = "",
    chunks: list[tuple[str, str]] | None = None,
) -> Any:
    grounding_chunks = [
        SimpleNamespace(web=SimpleNamespace(uri=uri, title=title)) for uri, title in (chunks or [])
    ]
    return SimpleNamespace(
        text=text,
        candidates=[
            SimpleNamespace(
                content=SimpleNamespace(parts=[SimpleNamespace(text=text)]),
                grounding_metadata=SimpleNamespace(grounding_chunks=grounding_chunks),
            )
        ],
    )


def _make_fake_genai_client(
    *,
    response: Any = None,
    side_effect: Any = None,
) -> tuple[Any, AsyncMock]:
    mock_generate = AsyncMock(return_value=response, side_effect=side_effect)
    client = SimpleNamespace(
        aio=SimpleNamespace(models=SimpleNamespace(generate_content=mock_generate))
    )
    return client, mock_generate


# ---------------------------------------------------------------------------
# 1. Expanded Tier 1 Curated Catalog Tests
# ---------------------------------------------------------------------------


def test_all_curated_entries_are_allowlisted_https_and_unique() -> None:
    seen_canonical_urls: set[str] = set()
    for triggers, resource in _CURATED_TOPIC_ENTRIES:
        assert triggers, f"Empty triggers for {resource.title}"
        assert validate_official_resource_url(resource.url), (
            f"Curated URL failed allowlist/HTTPS validation: {resource.url}"
        )
        canon = canonicalize_resource_url(resource.url)
        assert canon not in seen_canonical_urls, f"Duplicate curated URL: {resource.url}"
        seen_canonical_urls.add(canon)


@pytest.mark.parametrize(
    ("query", "concepts", "expected_domain_substrings"),
    [
        (
            "Python asyncio coroutines and concurrency",
            ["asyncio", "concurrency"],
            ("docs.python.org", "realpython.com"),
        ),
        (
            "Testing Python applications with pytest fixtures",
            ["pytest", "unit testing"],
            ("docs.pytest.org", "docs.python.org"),
        ),
        (
            "Building REST APIs with FastAPI and Pydantic v2",
            ["fastapi", "pydantic"],
            ("fastapi.tiangolo.com", "docs.pydantic.dev"),
        ),
        (
            "Static typing in Python with typing and mypy",
            ["typing", "mypy"],
            ("docs.python.org", "mypy.readthedocs.io"),
        ),
        (
            "Modern Python packaging with uv pip and pyproject.toml",
            ["uv", "pyproject.toml", "packaging"],
            ("packaging.python.org", "docs.astral.sh"),
        ),
    ],
)
def test_tier1_python_granular_topics_return_at_least_three_verified_resources(
    query: str,
    concepts: list[str],
    expected_domain_substrings: tuple[str, ...],
) -> None:
    results = discover_curated_official_resources(
        query=query,
        unverified_concepts=concepts,
        limit=6,
    )
    assert len(results) >= 3, f"Expected >= 3 Tier 1 results for {query!r}, got {len(results)}"
    urls = [r.url for r in results]
    for dom in expected_domain_substrings:
        assert any(dom in u for u in urls), f"Expected domain {dom!r} in {urls}"


# ---------------------------------------------------------------------------
# 2. Hybrid 2-Tier Orchestration Tests (Step 4 MilestoneScopedTaskDecomposer)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_hybrid_orchestration_skips_tier2_when_tier1_meets_threshold() -> None:
    milestone = _make_milestone(
        title="Asyncio & Concurrent Python",
        unverified_concepts=("asyncio", "concurrency", "coroutine"),
        learning_outcomes=("Viết coroutine và TaskGroup với asyncio",),
    )
    spy_tier2 = _SpyGroundedPort(
        results=[
            LearningResource(
                resource_id="grounded_should_not_run",
                title="Should Not Be Called",
                url="https://example.org/unused",
                type="DOCS",
            )
        ]
    )
    decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=StubLLMAdapter(),
        knowledge_base=InMemoryKnowledgeBaseRepository(concepts=(), edges=(), resources=()),
        grounded_resource_discovery=spy_tier2,
    )

    prefetched = await decomposer._prefetch_resources_for_milestones(
        [milestone],
        goal_title="Master Python from 0",
    )
    resources = prefetched[milestone.id]
    assert len(resources) >= 3
    assert spy_tier2.calls == [], "Tier 2 must NOT be invoked when Tier 1 returns >= 3 resources"
    assert all(not r.resource_id.startswith("grounded_") for r in resources)


@pytest.mark.asyncio
async def test_hybrid_orchestration_invokes_tier2_when_tier1_below_threshold_dedupes_and_caps_at_12() -> (
    None
):
    milestone = _make_milestone(
        title="Trà đạo Nhật Bản (Chado) & Nghi lễ truyền thống",
        unverified_concepts=("chado", "matcha whisking", "kaiseki"),
        learning_outcomes=("Thực hành nghi thức pha trà cơ bản",),
    )
    # Seed 1 Tier 1 KB resource so len(tier1) == 1 < 3
    tier1_res = LearningResource(
        resource_id="res-tier1-tea",
        title="Existing Tea Reference",
        url="https://tea-museum.example.org/guide/",
        type="DOCS",
        description="Tier 1 item",
    )
    # Tier 2 returns 1 duplicate URL (without trailing slash) + 14 distinct verified items -> total capped at 12
    tier2_items = [
        LearningResource(
            resource_id="grounded_dup_url",
            title="Duplicate URL Without Trailing Slash",
            url="https://TEA-MUSEUM.example.org/guide",
            type="DOCS",
            description="Duplicate canonical URL",
        ),
        *[
            LearningResource(
                resource_id=f"grounded_tea_{i:02d}",
                title=f"Chado Guide #{i}",
                url=f"https://chado-archive.example.org/lesson-{i}",
                type="TUTORIAL",
                description=f"Verified Chado resource {i}",
                domain="chado-archive.example.org",
            )
            for i in range(14)
        ],
    ]
    spy_tier2 = _SpyGroundedPort(results=tier2_items)

    class _SingleItemKB:
        async def get_learning_resources_and_guidance(
            self, **kwargs: Any
        ) -> list[LearningResource]:
            del kwargs
            return [tier1_res]

    decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=StubLLMAdapter(),
        knowledge_base=_SingleItemKB(),  # type: ignore[arg-type]
        grounded_resource_discovery=spy_tier2,
    )

    prefetched = await decomposer._prefetch_resources_for_milestones(
        [milestone],
        goal_title="Học Trà đạo Nhật Bản",
    )
    resources = prefetched[milestone.id]
    # Once by name, then once for the outcome that the name does not mention.
    assert [c["milestone_title"] for c in spy_tier2.calls] == [
        milestone.title,
        "Thực hành nghi thức pha trà cơ bản",
    ]
    assert spy_tier2.calls[0]["goal_title"] == "Học Trà đạo Nhật Bản"
    assert 3 <= len(resources) <= 12
    # A catalog entry that does not name the topic gives way to the pages that do.
    assert all(r.resource_id != "res-tier1-tea" for r in resources)
    assert all(r.resource_id != "grounded_dup_url" for r in resources)
    canon_urls = [canonicalize_resource_url(r.url) for r in resources]
    assert len(canon_urls) == len(set(canon_urls))


@pytest.mark.asyncio
async def test_hybrid_orchestration_bounds_tier2_concurrency_and_fails_open(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "ai_grounded_resource_max_calls_per_job", 3)
    monkeypatch.setattr(get_settings(), "ai_grounded_resource_max_concurrency", 2)
    milestones = [
        _make_milestone(
            title=f"Nghệ thuật gốm Bát Tràng phần {i}",
            sequence_order=i,
            unverified_concepts=(f"ceramic_glaze_{i}",),
        )
        for i in range(1, 7)
    ]
    spy_tier2 = _SpyGroundedPort(
        results=[
            LearningResource(
                resource_id="grounded_ceramic_1",
                title="Ceramic Glaze Chemistry",
                url="https://ceramics.example.org/glaze",
                type="DOCS",
            )
        ],
        delay_seconds=0.05,
    )
    decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=StubLLMAdapter(),
        knowledge_base=InMemoryKnowledgeBaseRepository(concepts=(), edges=(), resources=()),
        grounded_resource_discovery=spy_tier2,
    )
    prefetched = await decomposer._prefetch_resources_for_milestones(
        milestones,
        goal_title="Làm gốm thủ công",
    )
    assert len(spy_tier2.calls) == 3
    assert spy_tier2.peak_concurrent_calls <= 2
    assert sum(1 for m in milestones if len(prefetched[m.id]) == 1) == 3

    # Fail-open when Tier 2 raises an unexpected exception
    failing_tier2 = _SpyGroundedPort(raise_exc=RuntimeError("Gemini 503"))
    decomposer_fail_open = MilestoneScopedTaskDecomposer(
        llm_provider=StubLLMAdapter(),
        knowledge_base=InMemoryKnowledgeBaseRepository(concepts=(), edges=(), resources=()),
        grounded_resource_discovery=failing_tier2,
    )
    res_fail_open = await decomposer_fail_open._prefetch_resources_for_milestones(
        [milestones[0]],
        goal_title="Làm gốm thủ công",
    )
    assert res_fail_open[milestones[0].id] == []


# ---------------------------------------------------------------------------
# 3. GeminiGroundedResourceDiscoveryAdapter Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_gemini_adapter_extracts_only_grounding_chunks_and_filters_ssrf_and_unreachable() -> (
    None
):
    # Model text contains hallucinated URLs that MUST be ignored completely!
    response = _make_fake_genai_response(
        text="Read https://hallucinated-from-text.example.org/fake and https://docs.python.org/3/",
        chunks=[
            ("https://127.0.0.1/admin", "Loopback SSRF"),
            ("https://localhost:8443/internal", "Localhost SSRF"),
            ("https://169.254.169.254/latest/meta-data", "Metadata SSRF"),
            ("http://insecure.example.org/guide", "Plain HTTP"),
            ("https://quora.com/low-quality-answer", "Blocked Spam Domain"),
            ("https://unreachable.example.org/404", "Broken Page"),
            ("https://authoritative.example.org/handbook", "Authoritative Ceramic Handbook"),
            ("https://www.youtube.com/watch?v=abc123", "Ceramic Wheel Tutorial Video"),
        ],
    )
    client, mock_generate = _make_fake_genai_client(response=response)

    fetcher = SafeUrlFetcher(timeout_seconds=2.0)
    probed_urls: list[str] = []

    async def _fake_probe(
        url: str,
        *,
        url_validator: Any = None,
        user_agent: str = "",
    ) -> bool:
        del user_agent
        probed_urls.append(url)
        if url_validator is not None and not url_validator(url):
            return False
        return "unreachable" not in url

    fetcher.probe_reachable = _fake_probe  # type: ignore[method-assign]

    adapter = GeminiGroundedResourceDiscoveryAdapter(
        api_key="test-key",
        genai_client=client,
        url_fetcher=fetcher,
    )
    results = await adapter.discover_for_milestone(
        goal_title="Ceramic Arts",
        milestone_title="Wheel Throwing Fundamentals",
        concepts=["centering clay", "throwing"],
        limit=6,
    )

    assert mock_generate.await_count == 1
    assert len(results) == 2
    returned_urls = [r.url for r in results]
    assert "https://authoritative.example.org/handbook" in returned_urls
    assert "https://www.youtube.com/watch?v=abc123" in returned_urls
    # Hallucinated text URL never probed or returned
    assert all("hallucinated-from-text" not in u for u in probed_urls)
    assert all("127.0.0.1" not in u for u in probed_urls)
    assert all("localhost" not in u for u in probed_urls)
    assert all("169.254.169.254" not in u for u in probed_urls)
    assert all("quora.com" not in u for u in probed_urls)

    # Deterministic grounded_<sha256_prefix> IDs & inferred types
    by_url = {r.url: r for r in results}
    assert by_url["https://authoritative.example.org/handbook"].resource_id.startswith("grounded_")
    assert by_url["https://authoritative.example.org/handbook"].type == "BOOK"
    assert by_url["https://www.youtube.com/watch?v=abc123"].type == "VIDEO"


@pytest.mark.asyncio
async def test_gemini_adapter_resolves_vertex_grounding_redirect_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    response = _make_fake_genai_response(
        chunks=[
            (
                "https://vertexaisearch.cloud.google.com/grounding-api-redirect/safe-token",
                "Safe Redirected Guide",
            ),
            (
                "https://vertexaisearch.cloud.google.com/grounding-api-redirect/ssrf-token",
                "SSRF Redirect Attack",
            ),
        ]
    )
    client, _ = _make_fake_genai_client(response=response)

    import socket as _socket

    monkeypatch.setattr(
        _socket,
        "getaddrinfo",
        lambda host, port, *a, **kw: [
            (_socket.AF_INET, _socket.SOCK_STREAM, 6, "", ("93.184.216.34", int(port)))
        ],
    )

    def _handler(request: httpx.Request) -> httpx.Response:
        if "safe-token" in str(request.url):
            return httpx.Response(
                302,
                headers={"Location": "https://verified-target.example.org/guide"},
            )
        if "ssrf-token" in str(request.url):
            return httpx.Response(
                302,
                headers={"Location": "https://127.0.0.1/secret"},
            )
        if request.headers.get("host") == "verified-target.example.org":
            return httpx.Response(200)
        return httpx.Response(404)

    fetcher = SafeUrlFetcher(timeout_seconds=2.0, transport=httpx.MockTransport(_handler))
    adapter = GeminiGroundedResourceDiscoveryAdapter(
        api_key="test-key",
        genai_client=client,
        url_fetcher=fetcher,
    )
    results = await adapter.discover_for_milestone(
        goal_title="Niche Topic",
        milestone_title="Redirect Verification",
        concepts=["redirect"],
        limit=6,
    )
    assert len(results) == 1
    assert results[0].url == "https://verified-target.example.org/guide"
    assert results[0].domain == "verified-target.example.org"
    assert results[0].resource_id.startswith("grounded_")


@pytest.mark.asyncio
async def test_gemini_adapter_caches_repeated_queries_with_24h_ttl() -> None:
    response = _make_fake_genai_response(
        chunks=[("https://music-theory.example.org/counterpoint", "Species Counterpoint Guide")]
    )
    client, mock_generate = _make_fake_genai_client(response=response)
    fetcher = SafeUrlFetcher(timeout_seconds=2.0)
    fetcher.probe_reachable = AsyncMock(return_value=True)  # type: ignore[method-assign]
    fake_redis = _FakeRedisCache()

    adapter = GeminiGroundedResourceDiscoveryAdapter(
        api_key="test-key",
        genai_client=client,
        url_fetcher=fetcher,
        redis_client=fake_redis,
    )

    first = await adapter.discover_for_milestone(
        goal_title="Classical Composition",
        milestone_title="  Species Counterpoint ",
        concepts=["Voice Leading", "Fux Counterpoint"],
        limit=6,
    )
    # Different casing, whitespace, and concept order -> must hit cache!
    second = await adapter.discover_for_milestone(
        goal_title="Classical Composition",
        milestone_title="species counterpoint",
        concepts=["fux counterpoint", "voice leading"],
        limit=6,
    )

    assert len(first) == 1
    assert len(second) == 1
    assert first[0].resource_id == second[0].resource_id
    assert mock_generate.await_count == 1
    assert len(fake_redis.store) == 1
    _, stored_ttl = next(iter(fake_redis.store.values()))
    assert stored_ttl == DEFAULT_CACHE_TTL_SECONDS

    # Clearing memory cache still hits Redis cache without re-invoking Gemini
    adapter.clear_memory_cache()
    third = await adapter.discover_for_milestone(
        goal_title="Classical Composition",
        milestone_title="species counterpoint",
        concepts=["voice leading", "fux counterpoint"],
        limit=6,
    )
    assert len(third) == 1
    assert mock_generate.await_count == 1


@pytest.mark.asyncio
async def test_gemini_adapter_fails_open_on_timeout_and_exception_without_caching() -> None:
    async def _slow_call(**kwargs: Any) -> Any:
        del kwargs
        await asyncio.sleep(1.5)
        return _make_fake_genai_response(chunks=[("https://example.org/late", "Late")])

    client_timeout, mock_timeout = _make_fake_genai_client(side_effect=_slow_call)
    adapter_timeout = GeminiGroundedResourceDiscoveryAdapter(
        api_key="test-key",
        timeout_seconds=0.5,
        genai_client=client_timeout,
    )
    res_timeout = await adapter_timeout.discover_for_milestone(
        goal_title="Goal",
        milestone_title="Slow Topic",
        concepts=["slow"],
    )
    assert res_timeout == []
    assert mock_timeout.await_count == 1

    # Exception fails open and does NOT cache []
    client_err, mock_err = _make_fake_genai_client(side_effect=RuntimeError("API 500"))
    adapter_err = GeminiGroundedResourceDiscoveryAdapter(
        api_key="test-key",
        genai_client=client_err,
    )
    assert (
        await adapter_err.discover_for_milestone(
            goal_title="Goal", milestone_title="Error Topic", concepts=["err"]
        )
        == []
    )
    assert (
        await adapter_err.discover_for_milestone(
            goal_title="Goal", milestone_title="Error Topic", concepts=["err"]
        )
        == []
    )
    assert mock_err.await_count == 2


# ---------------------------------------------------------------------------
# 4. NoOp Adapter & Settings Wiring Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_noop_adapter_and_settings_factory_selection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    noop = NoOpGroundedResourceDiscoveryAdapter()
    assert (
        await noop.discover_for_milestone(
            goal_title="Any",
            milestone_title="Any",
            concepts=["any"],
        )
        == []
    )

    # Clear env vars to ensure deterministic settings checks
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.delenv("EXA_API_KEY", raising=False)
    monkeypatch.delenv("SEARXNG_BASE_URL", raising=False)

    # 1. Test environment -> NoOp
    monkeypatch.setattr(
        "src.planning.infrastructure.adapters.grounded_resource_discovery.get_settings",
        lambda: SimpleNamespace(
            environment="test",
            llm_provider="gemini",
            llm_api_key="live-key",
            ai_enable_grounded_resource_search=True,
        ),
    )
    assert isinstance(
        build_grounded_resource_discovery_from_settings(), NoOpGroundedResourceDiscoveryAdapter
    )

    # 2. Feature flag disabled -> NoOp
    monkeypatch.setattr(
        "src.planning.infrastructure.adapters.grounded_resource_discovery.get_settings",
        lambda: SimpleNamespace(
            environment="production",
            llm_provider="gemini",
            llm_api_key="live-key",
            ai_enable_grounded_resource_search=False,
        ),
    )
    assert isinstance(
        build_grounded_resource_discovery_from_settings(), NoOpGroundedResourceDiscoveryAdapter
    )

    # 4. Missing API key -> NoOp
    monkeypatch.setattr(
        "src.planning.infrastructure.adapters.grounded_resource_discovery.get_settings",
        lambda: SimpleNamespace(
            environment="production",
            llm_provider="gemini",
            llm_api_key="",
            embedding_api_key="",
            ai_enable_grounded_resource_search=True,
        ),
    )
    assert isinstance(
        build_grounded_resource_discovery_from_settings(), NoOpGroundedResourceDiscoveryAdapter
    )

    # 5. Live non-test Gemini with key -> GeminiGroundedResourceDiscoveryAdapter
    monkeypatch.setattr(
        "src.planning.infrastructure.adapters.grounded_resource_discovery.get_settings",
        lambda: SimpleNamespace(
            environment="development",
            llm_provider="gemini",
            llm_api_key="real-gemini-key",
            llm_base_url="",
            embedding_api_key="",
            redis_url="redis://localhost:6379/0",
            ai_enable_grounded_resource_search=True,
            ai_grounded_resource_timeout_seconds=8.0,
        ),
    )
    live_adapter = build_grounded_resource_discovery_from_settings()
    assert isinstance(live_adapter, GeminiGroundedResourceDiscoveryAdapter)
    assert live_adapter._base_url == ""
    assert live_adapter.endpoint_key == "google_direct"
    assert isinstance(get_grounded_resource_discovery(), GeminiGroundedResourceDiscoveryAdapter)


def test_grounded_settings_factory_blocks_custom_proxy_fallback_and_uses_direct_gemini_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Tier 2 must never fall back to a custom LLM proxy like CobHub without a direct Gemini key."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.delenv("EXA_API_KEY", raising=False)
    monkeypatch.delenv("SEARXNG_BASE_URL", raising=False)

    # 1. Custom proxy (CobHub) + no gemini_api_key/embedding_api_key -> NoOp (prevents 404 spam)
    monkeypatch.setattr(
        "src.planning.infrastructure.adapters.grounded_resource_discovery.get_settings",
        lambda: SimpleNamespace(
            environment="production",
            llm_provider="gemini",
            llm_api_key="cobhub-proxy-key",
            llm_base_url="https://cobhub-staging.coftech.dev",
            gemini_api_key="",
            embedding_api_key="",
            redis_url="redis://localhost:6379/0",
            ai_enable_grounded_resource_search=True,
        ),
    )
    assert isinstance(
        build_grounded_resource_discovery_from_settings(), NoOpGroundedResourceDiscoveryAdapter
    )

    # 2. Direct gemini_api_key set alongside custom proxy -> GeminiGrounded with base_url=""
    monkeypatch.setattr(
        "src.planning.infrastructure.adapters.grounded_resource_discovery.get_settings",
        lambda: SimpleNamespace(
            environment="production",
            llm_provider="gemini",
            llm_api_key="cobhub-proxy-key",
            llm_base_url="https://cobhub-staging.coftech.dev",
            gemini_api_key="AIza-direct-google-studio-key",
            embedding_api_key="",
            redis_url="redis://localhost:6379/0",
            ai_enable_grounded_resource_search=True,
        ),
    )
    direct_adapter = build_grounded_resource_discovery_from_settings()
    assert isinstance(direct_adapter, GeminiGroundedResourceDiscoveryAdapter)
    assert direct_adapter._api_key == "AIza-direct-google-studio-key"
    assert direct_adapter._base_url == ""
    assert direct_adapter.endpoint_key == "google_direct"

    # 3. Official Google AI Studio llm_base_url allows llm_api_key fallback directly
    monkeypatch.setattr(
        "src.planning.infrastructure.adapters.grounded_resource_discovery.get_settings",
        lambda: SimpleNamespace(
            environment="production",
            llm_provider="gemini",
            llm_api_key="AIza-official-llm-key",
            llm_base_url="https://generativelanguage.googleapis.com/v1beta",
            gemini_api_key="",
            embedding_api_key="",
            redis_url="redis://localhost:6379/0",
            ai_enable_grounded_resource_search=True,
        ),
    )
    official_host_adapter = build_grounded_resource_discovery_from_settings()
    assert isinstance(official_host_adapter, GeminiGroundedResourceDiscoveryAdapter)
    assert official_host_adapter._api_key == "AIza-official-llm-key"
    assert official_host_adapter._base_url == ""
    assert official_host_adapter.endpoint_key == "google_direct"

    # 4. Spoofed lookalike host, credentials, or non-443 port are rejected -> NoOp
    for bad_url in (
        "https://generativelanguage.googleapis.com.evil.example",
        "https://user:pass@generativelanguage.googleapis.com/v1beta",
        "https://generativelanguage.googleapis.com:8443/v1beta",
    ):
        monkeypatch.setattr(
            "src.planning.infrastructure.adapters.grounded_resource_discovery.get_settings",
            lambda _url=bad_url: SimpleNamespace(
                environment="production",
                llm_provider="gemini",
                llm_api_key="proxy-key",
                llm_base_url=_url,
                gemini_api_key="",
                embedding_api_key="",
                redis_url="redis://localhost:6379/0",
                ai_enable_grounded_resource_search=True,
            ),
        )
        assert isinstance(
            build_grounded_resource_discovery_from_settings(), NoOpGroundedResourceDiscoveryAdapter
        )

    # 5. Non-Google embedding provider (local) with embedding_api_key does NOT enable grounding
    monkeypatch.setattr(
        "src.planning.infrastructure.adapters.grounded_resource_discovery.get_settings",
        lambda: SimpleNamespace(
            environment="production",
            llm_provider="gemini",
            llm_api_key="cobhub-proxy-key",
            llm_base_url="https://cobhub-staging.coftech.dev",
            gemini_api_key="",
            embedding_provider="local",
            embedding_api_key="local-embed-token",
            embedding_base_url="https://embed-staging.coftech.dev",
            redis_url="redis://localhost:6379/0",
            ai_enable_grounded_resource_search=True,
        ),
    )
    assert isinstance(
        build_grounded_resource_discovery_from_settings(), NoOpGroundedResourceDiscoveryAdapter
    )

    # 6. GEMINI_API_KEY env var takes precedence over embedding_api_key
    monkeypatch.setenv("GEMINI_API_KEY", "AIza-env-gemini-key")
    monkeypatch.setattr(
        "src.planning.infrastructure.adapters.grounded_resource_discovery.get_settings",
        lambda: SimpleNamespace(
            environment="production",
            llm_provider="gemini",
            llm_api_key="cobhub-proxy-key",
            llm_base_url="https://cobhub-staging.coftech.dev",
            gemini_api_key="",
            embedding_provider="google_ai_studio",
            embedding_api_key="AIza-embedding-key",
            embedding_base_url="",
            redis_url="redis://localhost:6379/0",
            ai_enable_grounded_resource_search=True,
        ),
    )
    env_precedence_adapter = build_grounded_resource_discovery_from_settings()
    assert isinstance(env_precedence_adapter, GeminiGroundedResourceDiscoveryAdapter)
    assert env_precedence_adapter._api_key == "AIza-env-gemini-key"
    assert env_precedence_adapter._base_url == ""
    assert env_precedence_adapter.endpoint_key == "google_direct"


def test_settings_gemini_api_key_aliases_and_log_redaction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Settings exposes optional gemini_api_key (GEMINI_API_KEY / GOOGLE_API_KEY) and logs redact both."""
    from src.shared_kernel.config import Settings
    from src.shared_kernel.logging import redact_pii_processor

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    assert Settings(_env_file=None).gemini_api_key == ""

    monkeypatch.setenv("GOOGLE_API_KEY", "google-alias-key")
    assert Settings(_env_file=None).gemini_api_key == "google-alias-key"

    monkeypatch.setenv("GEMINI_API_KEY", "gemini-primary-key")
    assert Settings(_env_file=None).gemini_api_key == "gemini-primary-key"

    redacted = redact_pii_processor(
        None,
        "info",
        {
            "event": "config_check",
            "gemini_api_key": "secret-1",
            "google_api_key": "secret-2",
            "nested": {"GEMINI_API_KEY": "secret-3", "GOOGLE_API_KEY": "secret-4"},
        },
    )
    assert redacted["gemini_api_key"] == "[REDACTED]"
    assert redacted["google_api_key"] == "[REDACTED]"
    assert redacted["nested"]["GEMINI_API_KEY"] == "[REDACTED]"
    assert redacted["nested"]["GOOGLE_API_KEY"] == "[REDACTED]"


def test_is_safe_grounded_url_guards() -> None:
    assert is_safe_grounded_url("https://docs.python.org/3/") is True
    assert is_safe_grounded_url("http://docs.python.org/3/") is False
    assert is_safe_grounded_url("https://127.0.0.1/test") is False
    assert is_safe_grounded_url("https://10.0.0.1/internal") is False
    assert is_safe_grounded_url("https://service.internal/docs") is False
    assert is_safe_grounded_url("https://bit.ly/short") is False
    assert is_safe_grounded_url("javascript:alert(1)") is False


@pytest.mark.asyncio
async def test_m5_resolve_grounding_redirect_405_uses_stream_without_body_download(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """M5: HTTP 405 on HEAD falls back to streamed GET with Range header and never downloads body."""
    import socket as _socket

    from src.planning.application.knowledge.safe_url_fetcher import SafeUrlFetcher

    monkeypatch.setattr(
        _socket,
        "getaddrinfo",
        lambda host, port, *a, **kw: [
            (_socket.AF_INET, _socket.SOCK_STREAM, 6, "", ("93.184.216.34", int(port)))
        ],
    )

    stream_calls: list[tuple[str, dict[str, str]]] = []
    body_read_called = False

    class _LargeStreamingBody(httpx.AsyncByteStream):
        async def __aiter__(self) -> Any:
            nonlocal body_read_called
            body_read_called = True
            yield b"x" * 1024

        async def aclose(self) -> None:
            return None

    def _handler(request: httpx.Request) -> httpx.Response:
        if request.method == "HEAD":
            return httpx.Response(405)
        stream_calls.append((request.method, dict(request.headers)))
        return httpx.Response(
            302,
            headers={"Location": "https://docs.python.org/3/tutorial/"},
            stream=_LargeStreamingBody(),
        )

    fetcher = SafeUrlFetcher(
        timeout_seconds=2.0,
        transport=httpx.MockTransport(_handler),
    )
    adapter = GeminiGroundedResourceDiscoveryAdapter(
        api_key="test-key",
        url_fetcher=fetcher,
    )

    resolved = await adapter._resolve_grounding_redirect(
        "https://vertexaisearch.cloud.google.com/grounding-api-redirect/abc123"
    )
    assert resolved == "https://docs.python.org/3/tutorial/"
    assert len(stream_calls) == 1
    assert stream_calls[0][0] == "GET"
    assert stream_calls[0][1].get("range") == "bytes=0-0"
    assert body_read_called is False


def test_l3_genai_client_rewrites_docker_localhost_base_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """L3: _get_genai_client rewrites localhost/127.0.0.1 to host.docker.internal inside Docker."""
    from src.planning.infrastructure.adapters.grounded_resource_discovery import (
        _rewrite_docker_localhost,
    )

    monkeypatch.setattr("os.path.exists", lambda p: p == "/.dockerenv")
    monkeypatch.delenv("RUNNING_IN_DOCKER", raising=False)
    assert _rewrite_docker_localhost("http://127.0.0.1:8045") == "http://host.docker.internal:8045"
    assert (
        _rewrite_docker_localhost("http://localhost:8045/v1")
        == "http://host.docker.internal:8045/v1"
    )

    captured_http_opts: list[Any] = []

    class _FakeClient:
        def __init__(self, **kwargs: Any) -> None:
            captured_http_opts.append(kwargs.get("http_options"))

    import google.genai as genai_mod

    monkeypatch.setattr(genai_mod, "Client", _FakeClient)
    adapter = GeminiGroundedResourceDiscoveryAdapter(
        api_key="proxy-key",
        base_url="http://127.0.0.1:8045",
    )
    adapter._get_genai_client()
    assert len(captured_http_opts) == 1
    assert captured_http_opts[0].base_url == "http://host.docker.internal:8045"

    # Outside Docker, localhost stays untouched
    monkeypatch.setattr("os.path.exists", lambda _p: False)
    assert _rewrite_docker_localhost("http://127.0.0.1:8045") == "http://127.0.0.1:8045"


# ---------------------------------------------------------------------------
# 5. Stage 2: Endpoint-Keyed Bulkhead, Process-Persistent Circuit Breaker,
#    CancelledError Isolation, Redis Lazy-Init & Shared Cache
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_endpoint_keyed_bulkhead_shares_same_gateway_and_isolates_google_direct() -> None:
    gateway_url_a = "https://cobhub.example.com:443/v1beta"
    gateway_url_b = "https://COBHUB.EXAMPLE.COM/v1"
    key_a = normalize_gateway_endpoint_key(gateway_url_a, "gemini")
    key_b = normalize_gateway_endpoint_key(gateway_url_b, "gemini")
    assert key_a == "https://cobhub.example.com"
    assert key_b == key_a
    assert normalize_gateway_endpoint_key("", "gemini") == "google_direct"
    assert normalize_gateway_endpoint_key("", "openai") == "provider:openai"

    # Hold the single slot on the shared cobhub gateway via acquire_gateway_slot
    slot_acquired = asyncio.Event()
    release_slot = asyncio.Event()

    async def _hold_gateway_slot() -> None:
        async with acquire_gateway_slot(key_a, max_concurrency=1, timeout_seconds=5.0):
            slot_acquired.set()
            await release_slot.wait()

    holder_task = asyncio.create_task(_hold_gateway_slot())
    await slot_acquired.wait()

    # 1. Grounded adapter targeting the SAME cobhub gateway must wait behind the shared slot
    shared_gateway_started = asyncio.Event()

    async def _shared_generate(**kwargs: Any) -> Any:
        del kwargs
        shared_gateway_started.set()
        return _make_fake_genai_response(
            chunks=[("https://docs.python.org/3/library/asyncio.html", "Asyncio Docs")]
        )

    shared_client, _ = _make_fake_genai_client(side_effect=_shared_generate)
    shared_fetcher = SafeUrlFetcher(timeout_seconds=1.0)
    shared_fetcher.probe_reachable = AsyncMock(return_value=True)  # type: ignore[method-assign]
    shared_adapter = GeminiGroundedResourceDiscoveryAdapter(
        api_key="proxy-key",
        base_url=gateway_url_b,
        genai_client=shared_client,
        url_fetcher=shared_fetcher,
        bulkhead_max_concurrency=1,
    )
    assert shared_adapter.endpoint_key == key_a

    shared_task = asyncio.create_task(
        shared_adapter.discover_for_milestone(
            goal_title="Python",
            milestone_title="Shared Gateway Test",
            concepts=["asyncio"],
        )
    )
    await asyncio.sleep(0)
    await asyncio.sleep(0)
    assert not shared_gateway_started.is_set(), (
        "Grounded adapter hitting same gateway URL must share bulkhead semaphore"
    )

    # 2. Grounded adapter hitting google_direct (empty base_url) is ISOLATED and runs immediately!
    direct_client, direct_mock = _make_fake_genai_client(
        response=_make_fake_genai_response(
            chunks=[("https://docs.python.org/3/tutorial/", "Python Direct Docs")]
        )
    )
    direct_fetcher = SafeUrlFetcher(timeout_seconds=1.0)
    direct_fetcher.probe_reachable = AsyncMock(return_value=True)  # type: ignore[method-assign]
    direct_adapter = GeminiGroundedResourceDiscoveryAdapter(
        api_key="direct-key",
        base_url="",
        genai_client=direct_client,
        url_fetcher=direct_fetcher,
    )
    assert direct_adapter.endpoint_key == "google_direct"

    direct_results = await direct_adapter.discover_for_milestone(
        goal_title="Python",
        milestone_title="Direct Google Endpoint Test",
        concepts=["python"],
    )
    assert len(direct_results) == 1
    assert direct_mock.await_count == 1
    assert not shared_gateway_started.is_set()

    # Release gateway holder -> shared_task now acquires slot and completes
    release_slot.set()
    await holder_task
    shared_results = await shared_task
    assert shared_gateway_started.is_set()
    assert len(shared_results) == 1

    # 3. Exhausted timeout budget raises LocalQueueTimeoutError cleanly
    with pytest.raises(LocalQueueTimeoutError):
        async with acquire_gateway_slot(key_a, max_concurrency=1, timeout_seconds=0.0):
            pass


@pytest.mark.asyncio
async def test_process_persistent_circuit_breaker_transitions_across_fresh_adapters() -> None:
    fake_clock = [100.0]
    endpoint_url = "https://cobhub-cb.example.com"
    endpoint_key = normalize_gateway_endpoint_key(endpoint_url, "gemini")
    telemetry_events: list[dict[str, Any]] = []

    def _new_adapter(
        *,
        client: Any,
        fetcher: SafeUrlFetcher | None = None,
    ) -> GeminiGroundedResourceDiscoveryAdapter:
        return GeminiGroundedResourceDiscoveryAdapter(
            api_key="key",
            base_url=endpoint_url,
            genai_client=client,
            url_fetcher=fetcher,
            circuit_failure_threshold=3,
            circuit_open_seconds=60.0,
            clock_fn=lambda: fake_clock[0],
            telemetry_callback=telemetry_events.append,
        )

    # 3 consecutive provider failures across 3 FRESH adapter instances -> CLOSED -> OPEN
    for i in range(3):
        fail_client, fail_mock = _make_fake_genai_client(
            side_effect=RuntimeError("503 UNAVAILABLE")
        )
        adapter = _new_adapter(client=fail_client)
        res = await adapter.discover_for_milestone(
            goal_title="Goal",
            milestone_title=f"CB Fail Topic {i}",
            concepts=[f"topic-{i}"],
        )
        assert res == []
        assert fail_mock.await_count == 1

    cb_open = get_grounded_circuit_breaker_state(endpoint_key)
    assert cb_open["state"] == "OPEN"
    assert cb_open["consecutive_failures"] == 3

    # 4th call on a FRESH adapter while OPEN -> fails open in 0ms without calling upstream
    blocked_client, blocked_mock = _make_fake_genai_client(
        response=_make_fake_genai_response(chunks=[("https://example.org/doc", "Doc")])
    )
    adapter_blocked = _new_adapter(client=blocked_client)
    res_blocked = await adapter_blocked.discover_for_milestone(
        goal_title="Goal",
        milestone_title="Blocked Topic",
        concepts=["blocked"],
    )
    assert res_blocked == []
    assert blocked_mock.await_count == 0
    assert adapter_blocked.last_telemetry["circuit_state"] == "OPEN"
    assert adapter_blocked.last_telemetry["failure_category"] == "GROUNDED_CIRCUIT_OPEN"

    # Advance fake clock past cooldown (60s) -> OPEN -> HALF_OPEN allows strictly 1 probe
    fake_clock[0] += 60.0
    probe_entered = asyncio.Event()
    probe_release = asyncio.Event()

    async def _slow_half_open_probe(**kwargs: Any) -> Any:
        del kwargs
        probe_entered.set()
        await probe_release.wait()
        return _make_fake_genai_response(
            chunks=[("https://docs.python.org/3/library/typing.html", "Typing Docs")]
        )

    probe_client, probe_mock = _make_fake_genai_client(side_effect=_slow_half_open_probe)
    probe_fetcher = SafeUrlFetcher(timeout_seconds=1.0)
    probe_fetcher.probe_reachable = AsyncMock(return_value=True)  # type: ignore[method-assign]
    probe_adapter = _new_adapter(client=probe_client, fetcher=probe_fetcher)

    probe_task = asyncio.create_task(
        probe_adapter.discover_for_milestone(
            goal_title="Goal",
            milestone_title="Half Open Probe Success",
            concepts=["typing"],
        )
    )
    await probe_entered.wait()
    assert get_grounded_circuit_breaker_state(endpoint_key)["state"] == "HALF_OPEN"

    # Concurrent 2nd request while HALF_OPEN probe is in flight MUST fail open immediately!
    second_client, second_mock = _make_fake_genai_client(
        response=_make_fake_genai_response(chunks=[("https://example.org/second", "Second")])
    )
    second_adapter = _new_adapter(client=second_client)
    res_second = await second_adapter.discover_for_milestone(
        goal_title="Goal",
        milestone_title="Half Open Second Caller",
        concepts=["second"],
    )
    assert res_second == []
    assert second_mock.await_count == 0
    assert second_adapter.last_telemetry["failure_category"] == "GROUNDED_CIRCUIT_OPEN"

    # Let probe succeed -> HALF_OPEN -> CLOSED
    probe_release.set()
    probe_results = await probe_task
    assert len(probe_results) == 1
    assert probe_mock.await_count == 1
    cb_closed = get_grounded_circuit_breaker_state(endpoint_key)
    assert cb_closed["state"] == "CLOSED"
    assert cb_closed["consecutive_failures"] == 0

    # Now trip to OPEN again, advance cooldown, and fail HALF_OPEN probe -> HALF_OPEN -> OPEN
    for i in range(3):
        c, _ = _make_fake_genai_client(side_effect=TimeoutError("upstream timed out"))
        await _new_adapter(client=c).discover_for_milestone(
            goal_title="Goal",
            milestone_title=f"Re-open Topic {i}",
            concepts=[f"reopen-{i}"],
        )
    assert get_grounded_circuit_breaker_state(endpoint_key)["state"] == "OPEN"

    fake_clock[0] += 61.0
    fail_probe_client, fail_probe_mock = _make_fake_genai_client(
        side_effect=RuntimeError("429 RESOURCE_EXHAUSTED")
    )
    res_fail_probe = await _new_adapter(client=fail_probe_client).discover_for_milestone(
        goal_title="Goal",
        milestone_title="Half Open Probe Failure",
        concepts=["fail-probe"],
    )
    assert res_fail_probe == []
    assert fail_probe_mock.await_count == 1
    assert get_grounded_circuit_breaker_state(endpoint_key)["state"] == "OPEN"

    # Immediate call after failed HALF_OPEN probe is blocked again
    after_reopen_client, after_reopen_mock = _make_fake_genai_client(
        response=_make_fake_genai_response(chunks=[("https://example.org/after", "After")])
    )
    assert (
        await _new_adapter(client=after_reopen_client).discover_for_milestone(
            goal_title="Goal",
            milestone_title="After Reopen",
            concepts=["after"],
        )
        == []
    )
    assert after_reopen_mock.await_count == 0


@pytest.mark.asyncio
async def test_cancelled_error_never_increments_or_trips_grounded_circuit_breaker() -> None:
    fake_clock = [200.0]
    endpoint_url = "https://cobhub-cancel.example.com"
    endpoint_key = normalize_gateway_endpoint_key(endpoint_url, "gemini")

    # Cancel 5 times (> threshold 3): must NEVER increment consecutive_failures or open breaker!
    for i in range(5):
        entered = asyncio.Event()
        never_set = asyncio.Event()

        async def _blocking_generate(**kwargs: Any) -> Any:
            del kwargs
            entered.set()
            await never_set.wait()
            return _make_fake_genai_response()

        client, _ = _make_fake_genai_client(side_effect=_blocking_generate)
        adapter = GeminiGroundedResourceDiscoveryAdapter(
            api_key="key",
            base_url=endpoint_url,
            genai_client=client,
            circuit_failure_threshold=3,
            circuit_open_seconds=60.0,
            clock_fn=lambda: fake_clock[0],
        )
        task = asyncio.create_task(
            adapter.discover_for_milestone(
                goal_title="Goal",
                milestone_title=f"Cancelled Topic {i}",
                concepts=[f"cancel-{i}"],
            )
        )
        await entered.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    cb_state = get_grounded_circuit_breaker_state(endpoint_key)
    assert cb_state["state"] == "CLOSED"
    assert cb_state["consecutive_failures"] == 0

    # Also verify cancelling a HALF_OPEN probe releases probe lock without re-opening!
    for i in range(3):
        c, _ = _make_fake_genai_client(side_effect=RuntimeError("500 INTERNAL"))
        await GeminiGroundedResourceDiscoveryAdapter(
            api_key="key",
            base_url=endpoint_url,
            genai_client=c,
            circuit_failure_threshold=3,
            circuit_open_seconds=60.0,
            clock_fn=lambda: fake_clock[0],
        ).discover_for_milestone(
            goal_title="Goal", milestone_title=f"Trip {i}", concepts=[f"trip-{i}"]
        )
    assert get_grounded_circuit_breaker_state(endpoint_key)["state"] == "OPEN"

    fake_clock[0] += 60.0
    entered_ho = asyncio.Event()
    never_ho = asyncio.Event()

    async def _blocking_ho(**kwargs: Any) -> Any:
        del kwargs
        entered_ho.set()
        await never_ho.wait()
        return _make_fake_genai_response()

    c_ho, _ = _make_fake_genai_client(side_effect=_blocking_ho)
    task_ho = asyncio.create_task(
        GeminiGroundedResourceDiscoveryAdapter(
            api_key="key",
            base_url=endpoint_url,
            genai_client=c_ho,
            circuit_failure_threshold=3,
            circuit_open_seconds=60.0,
            clock_fn=lambda: fake_clock[0],
        ).discover_for_milestone(
            goal_title="Goal", milestone_title="HalfOpen Cancel", concepts=["ho"]
        )
    )
    await entered_ho.wait()
    task_ho.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task_ho

    ho_state = get_grounded_circuit_breaker_state(endpoint_key)
    assert ho_state["state"] == "HALF_OPEN"
    assert ho_state["half_open_probe_in_flight"] is False


@pytest.mark.asyncio
async def test_deps_get_grounded_resource_discovery_uses_lazy_initialized_redis_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_redis_clients: list[Any] = []
    from_url_calls: list[dict[str, Any]] = []

    def _fake_from_url(url: str, **kwargs: Any) -> Any:
        from_url_calls.append({"url": url, **kwargs})
        client = SimpleNamespace(
            url=url,
            kwargs=kwargs,
            ping=AsyncMock(return_value=True),
            get=AsyncMock(return_value=None),
            set=AsyncMock(return_value=True),
        )
        fake_redis_clients.append(client)
        return client

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.delenv("EXA_API_KEY", raising=False)
    monkeypatch.delenv("SEARXNG_BASE_URL", raising=False)
    monkeypatch.setattr("redis.asyncio.from_url", _fake_from_url)
    store = RedisSseJobStore(redis_url="redis://unit-test:6379/2")
    assert store._client is None

    monkeypatch.setattr("src.planning.presentation.deps.default_redis_sse_job_store", store)
    monkeypatch.setattr(
        "src.planning.infrastructure.adapters.grounded_resource_discovery.get_settings",
        lambda: SimpleNamespace(
            environment="development",
            llm_provider="gemini",
            llm_api_key="live-key",
            llm_base_url="",
            embedding_api_key="",
            redis_url="redis://unit-test:6379/2",
            ai_enable_grounded_resource_search=True,
            ai_grounded_resource_per_query_timeout_seconds=3.5,
            ai_grounded_cache_ttl_seconds=86400,
            ai_grounded_circuit_failure_threshold=3,
            ai_grounded_circuit_open_seconds=60,
        ),
    )

    adapter = get_grounded_resource_discovery()
    assert isinstance(adapter, GeminiGroundedResourceDiscoveryAdapter)
    assert store._client is not None
    assert adapter._redis_client is store._client
    assert from_url_calls[0]["socket_connect_timeout"] == 0.3
    assert from_url_calls[0]["socket_timeout"] == 1.5

    # Also verify lazy-init inside adapter reuses process/loop-level Redis client with timeouts
    from_url_calls.clear()
    adapter_a = GeminiGroundedResourceDiscoveryAdapter(
        api_key="live-key",
        redis_url="redis://shared-pool:6379/1",
    )
    adapter_b = GeminiGroundedResourceDiscoveryAdapter(
        api_key="live-key",
        redis_url="redis://shared-pool:6379/1",
    )
    client_a = await adapter_a._get_redis_client()
    client_b = await adapter_b._get_redis_client()
    assert client_a is not None
    assert client_b is client_a
    assert len(from_url_calls) == 1
    assert from_url_calls[0]["socket_connect_timeout"] == 1.5
    assert from_url_calls[0]["socket_timeout"] == 2.0


@pytest.mark.asyncio
async def test_no_negative_caching_on_error_timeout_or_empty_results() -> None:
    fake_redis = _FakeRedisCache()
    fail_client, fail_mock = _make_fake_genai_client(side_effect=TimeoutError("upstream timeout"))
    adapter_fail = GeminiGroundedResourceDiscoveryAdapter(
        api_key="key",
        base_url="https://cobhub-negcache.example.com",
        genai_client=fail_client,
        redis_client=fake_redis,
        circuit_failure_threshold=5,
    )
    assert (
        await adapter_fail.discover_for_milestone(
            goal_title="Goal",
            milestone_title="Transient Failure Topic",
            concepts=["resilience"],
        )
        == []
    )
    assert fail_mock.await_count == 1
    assert fake_redis.store == {}

    # Subsequent call on a fresh adapter sharing _SHARED_MEMORY_CACHE and fake_redis hits upstream
    ok_client, ok_mock = _make_fake_genai_client(
        response=_make_fake_genai_response(
            chunks=[("https://docs.python.org/3/library/asyncio.html", "Asyncio Guide")]
        )
    )
    ok_fetcher = SafeUrlFetcher(timeout_seconds=1.0)
    ok_fetcher.probe_reachable = AsyncMock(return_value=True)  # type: ignore[method-assign]
    adapter_ok = GeminiGroundedResourceDiscoveryAdapter(
        api_key="key",
        base_url="https://cobhub-negcache.example.com",
        genai_client=ok_client,
        url_fetcher=ok_fetcher,
        redis_client=fake_redis,
        circuit_failure_threshold=5,
    )
    recovered = await adapter_ok.discover_for_milestone(
        goal_title="Goal",
        milestone_title="Transient Failure Topic",
        concepts=["resilience"],
    )
    assert len(recovered) == 1
    assert ok_mock.await_count == 1
    assert len(fake_redis.store) == 1

    # Fresh adapter WITHOUT redis hits process-shared memory cache (0 upstream calls)
    mem_only_client, mem_only_mock = _make_fake_genai_client(
        response=_make_fake_genai_response(chunks=[])
    )
    adapter_mem = GeminiGroundedResourceDiscoveryAdapter(
        api_key="key",
        base_url="https://cobhub-negcache.example.com",
        genai_client=mem_only_client,
    )
    from_shared_mem = await adapter_mem.discover_for_milestone(
        goal_title="Goal",
        milestone_title="Transient Failure Topic",
        concepts=["resilience"],
    )
    assert len(from_shared_mem) == 1
    assert mem_only_mock.await_count == 0
    assert adapter_mem.last_telemetry["cache_hit"] is True


@pytest.mark.asyncio
async def test_postgresql_acid_deadlock_never_receives_cross_domain_fallback_resources(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """WS1: PostgreSQL ACID/Deadlock tasks must never get Pandas, Angular, or Fluent Python links."""
    import src.planning.application.services.milestone_scoped_decomposer as decomposer_mod

    async def _always_live(url: str) -> bool:
        del url
        return True

    monkeypatch.setattr(decomposer_mod, "verify_official_url_live", _always_live)

    forbidden_titles = {
        "Pandas Official Documentation",
        "Angular 21 Docs: Standalone Components, Signals & Zoneless",
        "Sách Fluent Python: Clear, Concise, and Effective Programming",
    }

    # 1. Direct match_task_fallback_resources against full VERIFIED_SEED_RESOURCES
    pg_task = {
        "task_id": "T-PG-1",
        "title": "Xử lý giao dịch ACID và phòng tránh Deadlock trong bảng dữ liệu hiện đại",
        "learning_objective": (
            "Phân tích mức cô lập, khóa dòng, khóa bảng dữ liệu tài chính và kiểm chứng trong PostgreSQL"
        ),
        "description": (
            "Thực hành tìm hiểu cách sử dụng MVCC, tối ưu truy vấn dữ liệu bảng và tái cấu trúc câu lệnh SQL."
        ),
        "concept_ids": [],
    }
    matched = match_task_fallback_resources(
        pg_task,
        VERIFIED_SEED_RESOURCES,
        goal_title="Làm chủ PostgreSQL và tối ưu truy vấn",
        limit=3,
    )
    matched_titles = {str(item.get("title") or "") for item in matched}
    assert not (matched_titles & forbidden_titles)
    assert all(
        "postgresql" in str(item.get("title") or "").lower()
        or str(item.get("domain") or "").lower() == "databases"
        for item in matched
    )

    # Generic Vietnamese overlap with NO genuine domain match must return []
    unrelated_task = {
        "task_id": "T-GEN-1",
        "title": "Phân tích dữ liệu bảng hiện đại trong thực hành tài chính mới",
        "learning_objective": "Tổng quan cách làm và kiểm chứng dòng dữ liệu cơ bản",
        "description": "Tìm hiểu cách sử dụng tài liệu chính thức nâng cao",
        "concept_ids": [],
    }
    assert match_task_fallback_resources(unrelated_task, VERIFIED_SEED_RESOURCES, limit=3) == []

    # 2. InMemoryKnowledgeBaseRepository query must not leak Pandas/Angular/Fluent Python
    kb = InMemoryKnowledgeBaseRepository()
    kb_hits = await kb.get_learning_resources_and_guidance(
        query=(
            "PostgreSQL ACID Transaction Deadlock xử lý dữ liệu bảng hiện đại "
            "phân tích tài chính tối ưu cấu trúc"
        ),
        domain="databases",
        limit=8,
    )
    kb_titles = {r.title for r in kb_hits}
    assert not (kb_titles & forbidden_titles)

    # 3. Poisoned cross-domain KB hits are filtered and do not suppress Tier 1 Curated Catalog
    class _CrossDomainNoiseKB:
        async def get_learning_resources_and_guidance(
            self,
            *,
            query: str | None = None,
            concept_ids: tuple[str, ...] | list[str] = (),
            domain: str | None = None,
            limit: int = 8,
        ) -> list[LearningResource]:
            del query, concept_ids, domain, limit
            return [
                LearningResource(
                    resource_id="res-pandas-noise",
                    title="Pandas Official Documentation",
                    url="https://pandas.pydata.org/docs/",
                    type="DOCS",
                    domain="python",
                    concept_id="py-pandas",
                    description="Xử lý dữ liệu bảng hiện đại trong Python",
                ),
                LearningResource(
                    resource_id="res-angular-noise",
                    title="Angular 21 Docs: Standalone Components, Signals & Zoneless",
                    url="https://angular.dev/guide/signals",
                    type="DOCS",
                    domain="frontend",
                    concept_id="fe-angular-signals",
                    description="Tài liệu thực hành frontend hiện đại",
                ),
                LearningResource(
                    resource_id="res-fluent-noise",
                    title="Sách Fluent Python: Clear, Concise, and Effective Programming",
                    url="https://www.oreilly.com/library/view/fluent-python-2nd/9781492056348/",
                    type="BOOK",
                    domain="python",
                    concept_id="py-fluent-python",
                    description="Kiến trúc dữ liệu và thực hành nâng cao",
                ),
            ]

    pg_milestone = _make_milestone(
        title="Giao dịch ACID, MVCC & Xử lý Deadlock trong bảng dữ liệu hiện đại",
        learning_outcomes=(
            "Phân tích khóa bảng, khóa dòng và tránh Deadlock trong hệ thống tài chính",
        ),
    )
    decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=StubLLMAdapter(),
        knowledge_base=_CrossDomainNoiseKB(),  # type: ignore[arg-type]
    )
    prefetched = await decomposer._prefetch_resources_for_milestones(
        [pg_milestone],
        goal_title="Làm chủ PostgreSQL từ cơ bản đến nâng cao",
    )
    prefetched_titles = {r.title for r in prefetched[pg_milestone.id]}
    assert not (prefetched_titles & forbidden_titles)
    assert "PostgreSQL Official Documentation" in prefetched_titles


# ---------------------------------------------------------------------------
# 6. Multi-Provider Tier 2 Adapters (Tavily -> Exa -> SearXNG -> Gemini)
# ---------------------------------------------------------------------------


def _make_stub_url_fetcher(
    *, unreachable_substrings: tuple[str, ...] = ("unreachable",)
) -> SafeUrlFetcher:
    fetcher = SafeUrlFetcher(timeout_seconds=2.0)

    async def _fake_probe(
        url: str,
        *,
        url_validator: Any = None,
        user_agent: str = "",
    ) -> bool:
        del user_agent
        if url_validator is not None and not url_validator(url):
            return False
        return not any(token in url for token in unreachable_substrings)

    fetcher.probe_reachable = _fake_probe  # type: ignore[method-assign]
    return fetcher


@pytest.mark.asyncio
async def test_tavily_adapter_success_ssrf_filtering_rate_limit_and_circuit_breaker() -> None:
    import json as _json

    captured_requests: list[tuple[dict[str, str], dict[str, Any]]] = []

    def _ok_handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert str(request.url) == "https://api.tavily.com/search"
        body = _json.loads(request.content.decode("utf-8"))
        captured_requests.append((dict(request.headers), body))
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "url": "https://127.0.0.1/admin",
                        "title": "Loopback SSRF",
                        "content": "Internal",
                    },
                    {
                        "url": "https://quora.com/spam-thread",
                        "title": "Blocked Low Quality",
                        "content": "Spam",
                    },
                    {
                        "url": "http://insecure.example.org/guide",
                        "title": "Plain HTTP",
                        "content": "Insecure",
                    },
                    {
                        "url": "https://unreachable.example.org/404",
                        "title": "Broken",
                        "content": "404",
                    },
                    {
                        "url": "https://docs.python.org/3/library/asyncio.html",
                        "title": "Python asyncio Documentation",
                        "content": "Official guide to writing concurrent code with async/await.",
                    },
                ]
            },
        )

    adapter = TavilyGroundedResourceDiscoveryAdapter(
        api_key="tvly-test-secret",
        url_fetcher=_make_stub_url_fetcher(),
        http_transport=httpx.MockTransport(_ok_handler),
    )
    assert adapter.endpoint_key == "tavily"

    results = await adapter.discover_for_milestone(
        goal_title="Master Python Concurrency",
        milestone_title="Asyncio Event Loop",
        concepts=["asyncio", "coroutines"],
        limit=6,
    )
    assert len(results) == 1
    assert results[0].url == "https://docs.python.org/3/library/asyncio.html"
    assert results[0].resource_id.startswith("grounded_")
    assert results[0].domain == "docs.python.org"
    assert "Official guide to writing concurrent code" in results[0].description

    # Auth sent via Authorization Bearer header, NOT in JSON body
    assert len(captured_requests) == 1
    headers, body = captured_requests[0]
    assert headers.get("authorization") == "Bearer tvly-test-secret"
    assert "api_key" not in body
    assert body["search_depth"] == "basic"
    assert body["include_answer"] is False

    # HTTP 429 rate-limit fails gracefully with [] and opens Tavily circuit breaker after threshold
    clear_shared_grounded_memory_cache()
    rate_limit_calls = 0

    def _rate_limit_handler(request: httpx.Request) -> httpx.Response:
        nonlocal rate_limit_calls
        del request
        rate_limit_calls += 1
        return httpx.Response(429, json={"detail": "Rate limit exceeded"})

    cb_adapter = TavilyGroundedResourceDiscoveryAdapter(
        api_key="tvly-test-secret",
        url_fetcher=_make_stub_url_fetcher(),
        http_transport=httpx.MockTransport(_rate_limit_handler),
        circuit_failure_threshold=2,
        circuit_open_seconds=60.0,
    )
    for i in range(2):
        res = await cb_adapter.discover_for_milestone(
            goal_title="Goal",
            milestone_title=f"Rate Limited Topic {i}",
            concepts=[f"rl-{i}"],
        )
        assert res == []
        assert cb_adapter.last_telemetry["failure_category"] == "UPSTREAM_RATE_LIMITED"

    assert get_grounded_circuit_breaker_state("tavily")["state"] == "OPEN"
    assert rate_limit_calls == 2

    # 3rd call short-circuits without hitting Tavily HTTP endpoint
    blocked = await cb_adapter.discover_for_milestone(
        goal_title="Goal",
        milestone_title="Rate Limited Topic 2",
        concepts=["rl-2"],
    )
    assert blocked == []
    assert rate_limit_calls == 2
    assert cb_adapter.last_telemetry["failure_category"] == "GROUNDED_CIRCUIT_OPEN"


@pytest.mark.asyncio
async def test_exa_adapter_success_ssrf_filtering_and_rate_limit_graceful_empty() -> None:
    import json as _json

    captured_headers: list[dict[str, str]] = []
    captured_bodies: list[dict[str, Any]] = []

    def _ok_handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert str(request.url) == "https://api.exa.ai/search"
        captured_headers.append(dict(request.headers))
        captured_bodies.append(_json.loads(request.content.decode("utf-8")))
        return httpx.Response(
            200,
            json={
                "results": [
                    {"url": "https://169.254.169.254/latest/meta-data", "title": "Metadata SSRF"},
                    {"url": "https://localhost:8443/internal", "title": "Localhost SSRF"},
                    {
                        "url": "https://fastapi.tiangolo.com/tutorial/",
                        "title": "FastAPI Official Tutorial",
                        "highlights": ["Step-by-step guide to building APIs with FastAPI."],
                    },
                ]
            },
        )

    adapter = ExaGroundedResourceDiscoveryAdapter(
        api_key="exa-test-secret",
        url_fetcher=_make_stub_url_fetcher(),
        http_transport=httpx.MockTransport(_ok_handler),
    )
    assert adapter.endpoint_key == "exa"

    results = await adapter.discover_for_milestone(
        goal_title="Build Web APIs",
        milestone_title="FastAPI Dependency Injection",
        concepts=["fastapi", "depends"],
        limit=6,
    )
    assert len(results) == 1
    assert results[0].url == "https://fastapi.tiangolo.com/tutorial/"
    assert results[0].resource_id.startswith("grounded_")
    assert results[0].domain == "fastapi.tiangolo.com"
    assert results[0].type == "TUTORIAL"
    assert "Step-by-step guide" in results[0].description
    assert captured_headers[0].get("x-api-key") == "exa-test-secret"
    assert captured_bodies[0]["type"] == "auto"

    # 429 rate-limit returns [] cleanly without raising
    clear_shared_grounded_memory_cache()
    rl_adapter = ExaGroundedResourceDiscoveryAdapter(
        api_key="exa-test-secret",
        url_fetcher=_make_stub_url_fetcher(),
        http_transport=httpx.MockTransport(lambda _req: httpx.Response(429)),
    )
    rl_res = await rl_adapter.discover_for_milestone(
        goal_title="Goal",
        milestone_title="Exa Rate Limit",
        concepts=["exa-rl"],
    )
    assert rl_res == []
    assert rl_adapter.last_telemetry["failure_category"] == "UPSTREAM_RATE_LIMITED"


@pytest.mark.asyncio
async def test_searxng_adapter_success_ssrf_filtering_and_connection_error_graceful_empty() -> None:
    captured_params: list[dict[str, str]] = []

    def _ok_handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/search"
        captured_params.append(dict(request.url.params))
        return httpx.Response(
            200,
            json={
                "results": [
                    {"url": "https://10.0.0.5/secret", "title": "Private IP SSRF", "content": "x"},
                    {"url": "https://bit.ly/short-link", "title": "Shortener", "content": "x"},
                    {
                        "url": "https://www.postgresql.org/docs/current/mvcc.html",
                        "title": "PostgreSQL Concurrency Control (MVCC)",
                        "content": "Official PostgreSQL documentation on MVCC and isolation levels.",
                    },
                ]
            },
        )

    adapter = SearXNGGroundedResourceDiscoveryAdapter(
        base_url="https://search.example.org",
        url_fetcher=_make_stub_url_fetcher(),
        http_transport=httpx.MockTransport(_ok_handler),
    )
    assert adapter.endpoint_key == "searxng:search.example.org"

    results = await adapter.discover_for_milestone(
        goal_title="Làm chủ PostgreSQL",
        milestone_title="Giao dịch ACID và MVCC",
        concepts=["MVCC", "isolation levels"],
        limit=6,
    )
    assert len(results) == 1
    assert results[0].url == "https://www.postgresql.org/docs/current/mvcc.html"
    assert results[0].resource_id.startswith("grounded_")
    assert results[0].domain == "www.postgresql.org"
    assert captured_params[0]["format"] == "json"
    assert captured_params[0]["categories"] == "general"
    assert captured_params[0]["language"] == "all"

    # Connection error returns [] gracefully without raising
    clear_shared_grounded_memory_cache()

    def _conn_error_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    err_adapter = SearXNGGroundedResourceDiscoveryAdapter(
        base_url="http://localhost:8888",
        url_fetcher=_make_stub_url_fetcher(),
        http_transport=httpx.MockTransport(_conn_error_handler),
    )
    assert err_adapter.endpoint_key == "searxng:localhost:8888"
    err_res = await err_adapter.discover_for_milestone(
        goal_title="Goal",
        milestone_title="SearXNG Offline",
        concepts=["offline"],
    )
    assert err_res == []
    assert err_adapter.last_telemetry["failure_category"] == "UPSTREAM_PROVIDER_ERROR"


@pytest.mark.asyncio
async def test_chained_adapter_failover_order_and_short_circuit_on_primary_success() -> None:
    call_order: list[str] = []

    def _tavily_429(request: httpx.Request) -> httpx.Response:
        del request
        call_order.append("tavily")
        return httpx.Response(429)

    def _exa_500(request: httpx.Request) -> httpx.Response:
        del request
        call_order.append("exa")
        return httpx.Response(500)

    def _searxng_ok(request: httpx.Request) -> httpx.Response:
        del request
        call_order.append("searxng")
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "url": "https://doc.rust-lang.org/book/ch04-00-understanding-ownership.html",
                        "title": "The Rust Programming Language: Understanding Ownership",
                        "content": "Ownership is Rust's most unique feature.",
                    }
                ]
            },
        )

    fetcher = _make_stub_url_fetcher()
    tavily = TavilyGroundedResourceDiscoveryAdapter(
        api_key="tvly-k",
        url_fetcher=fetcher,
        http_transport=httpx.MockTransport(_tavily_429),
    )
    exa = ExaGroundedResourceDiscoveryAdapter(
        api_key="exa-k",
        url_fetcher=fetcher,
        http_transport=httpx.MockTransport(_exa_500),
    )
    searxng = SearXNGGroundedResourceDiscoveryAdapter(
        base_url="https://searx.example.org",
        url_fetcher=fetcher,
        http_transport=httpx.MockTransport(_searxng_ok),
    )
    gemini_client, gemini_mock = _make_fake_genai_client(
        response=_make_fake_genai_response(
            chunks=[("https://example.org/should-not-run", "Unused Gemini")]
        )
    )
    gemini = GeminiGroundedResourceDiscoveryAdapter(
        api_key="gem-k",
        genai_client=gemini_client,
        url_fetcher=fetcher,
    )

    telemetry_events: list[dict[str, Any]] = []
    chain = ChainedGroundedResourceDiscoveryAdapter([tavily, exa, searxng, gemini])
    results = await chain.discover_for_milestone(
        goal_title="Learn Rust",
        milestone_title="Ownership and Borrowing",
        concepts=["ownership", "borrowing"],
        limit=6,
        timeout_seconds=5.0,
        telemetry_callback=telemetry_events.append,
    )

    assert call_order == ["tavily", "exa", "searxng"]
    assert gemini_mock.await_count == 0
    assert len(results) == 1
    assert results[0].url == "https://doc.rust-lang.org/book/ch04-00-understanding-ownership.html"
    assert [ev["provider"] for ev in telemetry_events] == ["tavily", "exa", "searxng"]
    assert telemetry_events[0]["failure_category"] == "UPSTREAM_RATE_LIMITED"
    assert telemetry_events[1]["failure_category"] == "UPSTREAM_HTTP_5XX"
    assert telemetry_events[2]["verified_count"] == 1
    assert chain.last_telemetry["selected_provider"] == "searxng"

    # Stopping immediately when Tavily succeeds: Exa and SearXNG must NEVER be called!
    clear_shared_grounded_memory_cache()
    reset_grounded_circuit_breakers()
    primary_calls: list[str] = []

    def _tavily_ok(request: httpx.Request) -> httpx.Response:
        del request
        primary_calls.append("tavily")
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "url": "https://go.dev/doc/effective_go",
                        "title": "Effective Go",
                        "content": "Official Go style and idiom handbook.",
                    }
                ]
            },
        )

    def _never_called(name: str) -> Any:
        def _handler(request: httpx.Request) -> httpx.Response:
            del request
            primary_calls.append(name)
            return httpx.Response(200, json={"results": []})

        return _handler

    chain_primary = ChainedGroundedResourceDiscoveryAdapter(
        [
            TavilyGroundedResourceDiscoveryAdapter(
                api_key="tvly-k",
                url_fetcher=fetcher,
                http_transport=httpx.MockTransport(_tavily_ok),
            ),
            ExaGroundedResourceDiscoveryAdapter(
                api_key="exa-k",
                url_fetcher=fetcher,
                http_transport=httpx.MockTransport(_never_called("exa")),
            ),
            SearXNGGroundedResourceDiscoveryAdapter(
                base_url="https://searx.example.org",
                url_fetcher=fetcher,
                http_transport=httpx.MockTransport(_never_called("searxng")),
            ),
        ]
    )
    primary_results = await chain_primary.discover_for_milestone(
        goal_title="Learn Go",
        milestone_title="Idiomatic Go",
        concepts=["goroutines", "interfaces"],
    )
    assert primary_calls == ["tavily"]
    assert len(primary_results) == 1
    assert primary_results[0].url == "https://go.dev/doc/effective_go"
    assert chain_primary.last_telemetry["selected_provider"] == "tavily"


def test_settings_factory_multi_provider_chain_order_single_provider_and_noop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for var in (
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "TAVILY_API_KEY",
        "EXA_API_KEY",
        "SEARXNG_BASE_URL",
    ):
        monkeypatch.delenv(var, raising=False)

    # 1. All 4 configured -> ChainedGroundedResourceDiscoveryAdapter in exact order [Exa, Tavily, SearXNG, Gemini]
    monkeypatch.setattr(
        "src.planning.infrastructure.adapters.grounded_resource_discovery.get_settings",
        lambda: SimpleNamespace(
            environment="production",
            llm_provider="gemini",
            llm_api_key="cobhub-proxy-key",
            llm_base_url="https://cobhub-staging.coftech.dev",
            tavily_api_key="tvly-key",
            exa_api_key="exa-key",
            searxng_base_url="https://searx.example.org",
            gemini_api_key="AIza-direct-key",
            embedding_api_key="",
            redis_url="redis://localhost:6379/0",
            ai_enable_grounded_resource_search=True,
        ),
    )
    full_chain = build_grounded_resource_discovery_from_settings()
    assert isinstance(full_chain, ChainedGroundedResourceDiscoveryAdapter)
    assert [type(a) for a in full_chain.adapters] == [
        ExaGroundedResourceDiscoveryAdapter,
        TavilyGroundedResourceDiscoveryAdapter,
        SearXNGGroundedResourceDiscoveryAdapter,
        GeminiGroundedResourceDiscoveryAdapter,
    ]

    # 2. Custom LLM proxy (CobHub) WITHOUT direct Gemini key still wires [Exa, Tavily, SearXNG]
    monkeypatch.setattr(
        "src.planning.infrastructure.adapters.grounded_resource_discovery.get_settings",
        lambda: SimpleNamespace(
            environment="production",
            llm_provider="gemini",
            llm_api_key="cobhub-proxy-key",
            llm_base_url="https://cobhub-staging.coftech.dev",
            tavily_api_key="tvly-key",
            exa_api_key="exa-key",
            searxng_base_url="https://searx.example.org",
            gemini_api_key="",
            embedding_api_key="",
            redis_url="redis://localhost:6379/0",
            ai_enable_grounded_resource_search=True,
        ),
    )
    proxy_safe_chain = build_grounded_resource_discovery_from_settings()
    assert isinstance(proxy_safe_chain, ChainedGroundedResourceDiscoveryAdapter)
    assert [type(a) for a in proxy_safe_chain.adapters] == [
        ExaGroundedResourceDiscoveryAdapter,
        TavilyGroundedResourceDiscoveryAdapter,
        SearXNGGroundedResourceDiscoveryAdapter,
    ]

    # 3. Single provider configured -> returns that concrete adapter directly (not wrapped)
    for overrides, expected_cls in (
        ({"tavily_api_key": "tvly-only"}, TavilyGroundedResourceDiscoveryAdapter),
        ({"exa_api_key": "exa-only"}, ExaGroundedResourceDiscoveryAdapter),
        ({"searxng_base_url": "http://localhost:8888"}, SearXNGGroundedResourceDiscoveryAdapter),
        ({"gemini_api_key": "AIza-only"}, GeminiGroundedResourceDiscoveryAdapter),
    ):
        base_ns = {
            "environment": "production",
            "llm_provider": "gemini",
            "llm_api_key": "cobhub-proxy-key",
            "llm_base_url": "https://cobhub-staging.coftech.dev",
            "tavily_api_key": "",
            "exa_api_key": "",
            "searxng_base_url": "",
            "gemini_api_key": "",
            "embedding_api_key": "",
            "redis_url": "redis://localhost:6379/0",
            "ai_enable_grounded_resource_search": True,
            **overrides,
        }
        monkeypatch.setattr(
            "src.planning.infrastructure.adapters.grounded_resource_discovery.get_settings",
            lambda _ns=base_ns: SimpleNamespace(**_ns),
        )
        single = build_grounded_resource_discovery_from_settings()
        assert isinstance(single, expected_cls)

    # 4. None configured -> NoOpGroundedResourceDiscoveryAdapter
    monkeypatch.setattr(
        "src.planning.infrastructure.adapters.grounded_resource_discovery.get_settings",
        lambda: SimpleNamespace(
            environment="production",
            llm_provider="gemini",
            llm_api_key="",
            llm_base_url="",
            tavily_api_key="",
            exa_api_key="",
            searxng_base_url="",
            gemini_api_key="",
            embedding_api_key="",
            redis_url="redis://localhost:6379/0",
            ai_enable_grounded_resource_search=True,
        ),
    )
    assert isinstance(
        build_grounded_resource_discovery_from_settings(),
        NoOpGroundedResourceDiscoveryAdapter,
    )


def test_settings_and_log_redaction_for_tavily_exa_and_searxng(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from src.shared_kernel.config import Settings
    from src.shared_kernel.logging import redact_pii_processor

    for var in ("TAVILY_API_KEY", "EXA_API_KEY", "SEARXNG_BASE_URL"):
        monkeypatch.delenv(var, raising=False)
    defaults = Settings(_env_file=None)
    assert defaults.tavily_api_key == ""
    assert defaults.exa_api_key == ""
    assert defaults.searxng_base_url == ""

    monkeypatch.setenv("TAVILY_API_KEY", "tvly-secret-123")
    monkeypatch.setenv("EXA_API_KEY", "exa-secret-456")
    monkeypatch.setenv("SEARXNG_BASE_URL", "https://search.example.org")
    loaded = Settings(_env_file=None)
    assert loaded.tavily_api_key == "tvly-secret-123"
    assert loaded.exa_api_key == "exa-secret-456"
    assert loaded.searxng_base_url == "https://search.example.org"

    redacted = redact_pii_processor(
        None,
        "info",
        {
            "event": "tier2_search",
            "tavily_api_key": "tvly-secret-123",
            "exa_api_key": "exa-secret-456",
            "x-api-key": "exa-header-secret",
            "nested": {
                "TAVILY_API_KEY": "tvly-nested",
                "EXA_API_KEY": "exa-nested",
                "X-API-Key": "header-nested",
            },
        },
    )
    assert redacted["tavily_api_key"] == "[REDACTED]"
    assert redacted["exa_api_key"] == "[REDACTED]"
    assert redacted["x-api-key"] == "[REDACTED]"
    assert redacted["nested"]["TAVILY_API_KEY"] == "[REDACTED]"
    assert redacted["nested"]["EXA_API_KEY"] == "[REDACTED]"
    assert redacted["nested"]["X-API-Key"] == "[REDACTED]"


@pytest.mark.asyncio
async def test_one_slow_site_does_not_cost_the_links_already_verified(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "src.planning.infrastructure.adapters.grounded_resource_discovery._PROBE_WINDOW_SECONDS",
        0.05,
    )
    fetcher = _make_stub_url_fetcher()

    async def _probe(url: str, **_: Any) -> bool:
        await asyncio.sleep(30 if "slow" in url else 0)
        return True

    monkeypatch.setattr(fetcher, "probe_reachable", _probe)
    pages = [
        {"url": f"https://{name}.example.org/ownership", "title": "Ownership", "content": ""}
        for name in ("slow", "fast")
    ]
    adapter = SearXNGGroundedResourceDiscoveryAdapter(
        base_url="https://searx.example.org",
        url_fetcher=fetcher,
        http_transport=httpx.MockTransport(lambda _r: httpx.Response(200, json={"results": pages})),
    )
    found = await asyncio.wait_for(
        adapter.discover_for_milestone(
            goal_title="Learn Rust", milestone_title="Ownership", concepts=["ownership"], limit=6
        ),
        timeout=2,
    )
    assert [r.url for r in found] == ["https://fast.example.org/ownership"]
