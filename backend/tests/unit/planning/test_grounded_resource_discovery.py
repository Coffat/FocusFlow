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
    validate_official_resource_url,
)
from src.planning.application.services.milestone_scoped_decomposer import (
    MilestoneScopedTaskDecomposer,
)
from src.planning.domain.models.knowledge_concept import LearningResource
from src.planning.domain.models.milestone import Milestone, MilestoneStatus
from src.planning.infrastructure.adapters.grounded_resource_discovery import (
    DEFAULT_CACHE_TTL_SECONDS,
    GeminiGroundedResourceDiscoveryAdapter,
    NoOpGroundedResourceDiscoveryAdapter,
    build_grounded_resource_discovery_from_settings,
    is_safe_grounded_url,
)
from src.planning.infrastructure.repositories.sqlalchemy_knowledge_base_repository import (
    InMemoryKnowledgeBaseRepository,
)
from src.planning.presentation.deps import get_grounded_resource_discovery
from tests.helpers.llm_stubs import StubLLMAdapter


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
    assert len(spy_tier2.calls) == 1
    assert spy_tier2.calls[0]["goal_title"] == "Học Trà đạo Nhật Bản"
    assert len(resources) == 12, f"Expected per-milestone cap of 12, got {len(resources)}"
    assert resources[0].resource_id == "res-tier1-tea"
    assert all(r.resource_id != "grounded_dup_url" for r in resources)
    canon_urls = [canonicalize_resource_url(r.url) for r in resources]
    assert len(canon_urls) == len(set(canon_urls))


@pytest.mark.asyncio
async def test_hybrid_orchestration_bounds_tier2_concurrency_and_fails_open() -> None:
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
    assert len(spy_tier2.calls) == 6
    assert spy_tier2.peak_concurrent_calls <= 3
    assert all(len(prefetched[m.id]) == 1 for m in milestones)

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

    # 2. Mock provider -> NoOp
    monkeypatch.setattr(
        "src.planning.infrastructure.adapters.grounded_resource_discovery.get_settings",
        lambda: SimpleNamespace(
            environment="development",
            llm_provider="mock",
            llm_api_key="live-key",
            ai_enable_grounded_resource_search=True,
        ),
    )
    assert isinstance(
        build_grounded_resource_discovery_from_settings(), NoOpGroundedResourceDiscoveryAdapter
    )

    # 3. Feature flag disabled -> NoOp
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
    assert isinstance(get_grounded_resource_discovery(), GeminiGroundedResourceDiscoveryAdapter)


def test_is_safe_grounded_url_guards() -> None:
    assert is_safe_grounded_url("https://docs.python.org/3/") is True
    assert is_safe_grounded_url("http://docs.python.org/3/") is False
    assert is_safe_grounded_url("https://127.0.0.1/test") is False
    assert is_safe_grounded_url("https://10.0.0.1/internal") is False
    assert is_safe_grounded_url("https://service.internal/docs") is False
    assert is_safe_grounded_url("https://bit.ly/short") is False
    assert is_safe_grounded_url("javascript:alert(1)") is False


@pytest.mark.asyncio
async def test_h1_taskiq_schedule_proposal_wires_real_grounded_resource_discovery(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """H1: Taskiq execute_ai_roadmap_generation passes real GroundedResourceDiscoveryPort, not Depends/None."""
    from contextlib import asynccontextmanager

    from uuid6 import uuid7

    from src.planning.application.services.learning_resource_discovery import (
        GroundedResourceDiscoveryPort,
    )
    from src.planning.presentation import tasks as planning_tasks
    from src.shared_kernel.infrastructure.worker import broker as broker_mod

    captured_kwargs: dict[str, Any] = {}

    class _FakeProposalUC:
        async def execute(self, **kwargs: Any) -> None:
            captured_kwargs["execute_args"] = kwargs

    def _spy_get_proposal_uc(**kwargs: Any) -> _FakeProposalUC:
        captured_kwargs["factory_kwargs"] = kwargs
        return _FakeProposalUC()

    @asynccontextmanager
    async def _fake_session_factory() -> Any:
        yield SimpleNamespace(rollback=AsyncMock())

    custom_discovery = NoOpGroundedResourceDiscoveryAdapter()
    monkeypatch.setattr(planning_tasks, "async_session_factory", _fake_session_factory)
    monkeypatch.setattr(
        planning_tasks,
        "get_execute_schedule_proposal_generation_use_case",
        _spy_get_proposal_uc,
    )
    # Stub lightweight session-based builders so no real DB session is needed
    for fn_name in (
        "get_planning_uow",
        "get_planning_quota_facade",
        "get_goal_repository",
        "get_roadmap_repository",
        "get_milestone_repository",
        "get_knowledge_base_repository",
        "get_planning_learner_memory_port",
        "get_knowledge_source_repository",
        "get_planning_workflow_repository",
        "get_schedule_proposal_repository",
        "get_planning_availability_query_port",
        "get_planning_learner_profile_port",
        "get_planning_execution_sync_port",
        "get_planning_user_query_port",
        "get_schedule_block_repository",
        "get_planning_calendar_connection_query_port",
    ):
        monkeypatch.setattr(
            planning_tasks, fn_name, lambda _s, _n=fn_name: SimpleNamespace(name=_n)
        )

    monkeypatch.setattr(
        broker_mod,
        "_dependency_overrides_provider",
        lambda: {get_grounded_resource_discovery: lambda: custom_discovery},
    )
    await planning_tasks.execute_ai_roadmap_generation(
        job_id=str(uuid7()),
        reservation_id=str(uuid7()),
        user_id=str(uuid7()),
        roadmap_id=str(uuid7()),
        job_type="SCHEDULE_PROPOSAL_GEN",
    )

    wired = captured_kwargs["factory_kwargs"]["grounded_resource_discovery"]
    assert wired is custom_discovery
    assert isinstance(wired, GroundedResourceDiscoveryPort)

    # Also verify without override: resolves default GroundedResourceDiscoveryPort (never Depends/None)
    monkeypatch.setattr(broker_mod, "_dependency_overrides_provider", lambda: {})
    await planning_tasks.execute_ai_roadmap_generation(
        job_id=str(uuid7()),
        reservation_id=str(uuid7()),
        user_id=str(uuid7()),
        roadmap_id=str(uuid7()),
        job_type="SCHEDULE_PROPOSAL_GEN",
    )
    default_wired = captured_kwargs["factory_kwargs"]["grounded_resource_discovery"]
    assert default_wired is not None
    assert isinstance(default_wired, GroundedResourceDiscoveryPort)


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
