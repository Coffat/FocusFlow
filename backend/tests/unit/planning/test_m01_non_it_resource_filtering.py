"""Unit tests for Major M-01: Non-IT Resource Discovery Leakage Fix & Non-IT Curated Catalog."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest
from uuid6 import uuid7

from src.planning.application.services.learning_quality import (
    resolve_task_resources_from_tool_results,
)
from src.planning.application.services.learning_resource_discovery import (
    _CURATED_TOPIC_ENTRIES,
    KNOWN_CATALOG_DOMAINS,
    discover_curated_official_resources,
    domains_compatible,
    infer_domain_context,
    knowledge_source_to_learning_resource,
    match_task_fallback_resources,
    resolve_resource_domains,
    tokenize_meaningful_terms,
    validate_official_resource_url,
)
from src.planning.application.services.milestone_scoped_decomposer import (
    MilestoneScopedTaskDecomposer,
)
from src.planning.application.services.roadmap_skills import TASK_DECOMPOSER_SKILL
from src.planning.domain.models.knowledge_concept import LearningResource
from src.planning.domain.models.knowledge_source import (
    KnowledgeIngestionStatus,
    KnowledgeSource,
    KnowledgeSourceType,
)
from src.planning.domain.models.milestone import Milestone, MilestoneStatus
from src.planning.infrastructure.repositories.sqlalchemy_knowledge_base_repository import (
    VERIFIED_SEED_CONCEPTS,
    VERIFIED_SEED_RESOURCES,
    InMemoryKnowledgeBaseRepository,
)
from tests.helpers.llm_stubs import StubLLMAdapter

_FORBIDDEN_IT_SUBSTRINGS = (
    "realpython.com",
    "postgresqltutorial.com",
    "docs.python.org",
    "postgresql.org",
    "fastapi.tiangolo.com",
    "angular.dev",
    "react.dev",
    "kubernetes.io",
)


def _make_milestone(
    *,
    title: str,
    learning_outcomes: tuple[str, ...] = (),
    required_concepts: tuple[str, ...] = (),
    unverified_concepts: tuple[str, ...] = (),
) -> Milestone:
    now = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    return Milestone(
        id=uuid4(),
        roadmap_id=uuid4(),
        sequence_order=1,
        title=title,
        learning_outcomes=learning_outcomes or (f"Hoàn thành {title}",),
        completion_criteria="Hoàn thành bài tập thực hành",
        estimated_effort_minutes=120,
        required_concepts=required_concepts,
        unverified_concepts=unverified_concepts,
        status=MilestoneStatus.APPROVED,
        created_at=now,
        updated_at=now,
    )


class _FakeKnowledgeSourceRepo:
    def __init__(self, sources: list[KnowledgeSource]) -> None:
        self._sources = sources

    async def list_sources_for_goal(self, goal_id: Any, user_id: Any) -> list[KnowledgeSource]:
        return [s for s in self._sources if s.goal_id == goal_id and s.user_id == user_id]


class _PoisonedITKnowledgeBase:
    """Simulated KB that always tries to return IT resources even for non-IT queries."""

    async def get_learning_resources_and_guidance(self, **kwargs: Any) -> list[LearningResource]:
        del kwargs
        return [
            LearningResource(
                resource_id="res-leak-realpython",
                title="Lập trình Hàm & Vòng lặp trong Python - Real Python",
                url="https://realpython.com/defining-your-own-python-function/",
                type="TUTORIAL",
                description="Thực hành định nghĩa hàm và lập trình Python.",
                domain="python",
                concept_id="py-control-flow-functions",
            ),
            LearningResource(
                resource_id="res-leak-pg",
                title="PostgreSQL Tutorial & Chuẩn hóa cơ sở dữ liệu 3NF",
                url="https://www.postgresqltutorial.com/",
                type="TUTORIAL",
                description="Thiết kế bảng và chuẩn hóa cơ sở dữ liệu.",
                domain="backend",
                concept_id="sql-relational-modeling",
            ),
            LearningResource(
                resource_id="res-leak-untagged-py",
                title="Python Tutorial for Functions",
                url="https://docs.python.org/3/tutorial/controlflow.html",
                type="DOCS",
                description="Untagged domain field but URL/title clearly Python.",
                domain="",
                concept_id="",
            ),
        ]


# ---------------------------------------------------------------------------
# 1. Fail-closed domains_compatible & Stopwords
# ---------------------------------------------------------------------------


def test_domains_compatible_is_fail_closed_for_specialized_catalog_domains() -> None:
    # Specialized catalog resources MUST be rejected when target_domains is empty
    assert domains_compatible(set(), {"python"}) is False
    assert domains_compatible(set(), {"backend"}) is False
    assert domains_compatible(set(), {"databases"}) is False
    assert domains_compatible(set(), {"accounting-finance"}) is False

    # Disjoint known domains MUST be rejected
    assert domains_compatible({"accounting-finance"}, {"python"}) is False
    assert domains_compatible({"accounting-finance"}, {"databases"}) is False
    assert domains_compatible({"design"}, {"system-design"}) is False
    assert domains_compatible({"system-design"}, {"design"}) is False

    # Non-specialized / untagged / learner / grounded resources remain allowed
    assert domains_compatible(set(), set()) is True
    assert domains_compatible({"accounting-finance"}, set()) is True

    # Cross-domain goals accept resources from any of their target domains
    assert domains_compatible({"python", "accounting-finance"}, {"python"}) is True
    assert domains_compatible({"python", "accounting-finance"}, {"accounting-finance"}) is True
    assert domains_compatible({"python", "accounting-finance"}, {"frontend"}) is False


def test_vietnamese_collision_unigrams_are_filtered_from_meaningful_terms() -> None:
    tokens = set(
        tokenize_meaningful_terms(
            "Lập báo cáo theo chuẩn hóa phương trình cơ sở hàm số quản lý hệ thống"
        )
    )
    for generic in ("lập", "trình", "hàm", "chuẩn", "hóa", "sở", "báo", "cáo", "phương", "quản"):
        assert generic not in tokens


# ---------------------------------------------------------------------------
# 2. Accounting & Finance Goal (Reproduces Exact M-01 UAT Defect)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_accounting_goal_discovers_accounting_resources_and_never_leaks_it_links() -> None:
    goal_title = "Tự học Kế toán quản trị và phân tích báo cáo tài chính cơ bản"
    accounting_tasks = [
        {
            "task_id": "T1",
            "title": "Phương trình kế toán cơ bản",
            "learning_objective": "Nắm vững phương trình Tài sản = Nợ phải trả + Vốn chủ sở hữu",
            "description": "Phân biệt các yếu tố trong phương trình kế toán và cách cân bằng.",
            "concept_ids": [],
        },
        {
            "task_id": "T2",
            "title": "Thực hành định khoản 10 nghiệp vụ kinh tế",
            "learning_objective": "Ghi nhận bút toán Nợ/Có chính xác cho 10 nghiệp vụ phát sinh",
            "description": "Thực hành định khoản kế toán vào sổ nhật ký chung và sổ cái.",
            "concept_ids": [],
        },
        {
            "task_id": "T3",
            "title": "Nắm vững cấu trúc Tài sản và Nguồn vốn trên Bảng cân đối kế toán",
            "learning_objective": "Đọc hiểu và phân loại tài sản ngắn hạn, dài hạn, nợ và vốn chủ",
            "description": "Phân tích bảng cân đối kế toán của doanh nghiệp thực tế.",
            "concept_ids": [],
        },
        {
            "task_id": "T4",
            "title": "Lập báo cáo tài chính theo Chuẩn mực kế toán",
            "learning_objective": "Lập bộ báo cáo tài chính cơ bản tuân thủ Thông tư 200 và chuẩn mực VAS/IFRS",
            "description": "Chuẩn hóa số liệu từ sổ cái lên báo cáo kết quả kinh doanh và lưu chuyển tiền tệ.",
            "concept_ids": [],
        },
    ]

    assert infer_domain_context(goal_title) == {"accounting-finance"}

    repo = InMemoryKnowledgeBaseRepository()
    for task in accounting_tasks:
        # 1) KB query must return accounting resources and ZERO IT links
        kb_hits = await repo.get_learning_resources_and_guidance(
            query=f"{goal_title} {task['title']}",
            limit=8,
        )
        assert kb_hits, f"Expected accounting KB hits for task {task['title']!r}"
        for res in kb_hits:
            assert res.domain == "accounting-finance"
            assert not any(bad in res.url for bad in _FORBIDDEN_IT_SUBSTRINGS)

        # 2) Curated discovery must return accounting resources and ZERO IT links
        curated_hits = discover_curated_official_resources(
            query=f"{goal_title} {task['title']}",
            limit=8,
        )
        assert len(curated_hits) >= 3, f"Expected >=3 curated hits for task {task['title']!r}"
        for res in curated_hits:
            assert res.domain == "accounting-finance"
            assert not any(bad in res.url for bad in _FORBIDDEN_IT_SUBSTRINGS)

        # 3) Fallback matcher against full VERIFIED_SEED_RESOURCES must NEVER leak IT links
        fallback_hits = match_task_fallback_resources(
            task,
            VERIFIED_SEED_RESOURCES,
            goal_title=goal_title,
            milestone_title="Cột mốc 1: Nguyên lý kế toán & Báo cáo tài chính",
            limit=3,
        )
        assert fallback_hits, f"Expected fallback accounting resources for {task['title']!r}"
        for item in fallback_hits:
            assert item["domain"] == "accounting-finance"
            assert not any(bad in item["url"] for bad in _FORBIDDEN_IT_SUBSTRINGS)

    # 4) End-to-end milestone prefetch with full KB + poisoned KB check
    m_acc = _make_milestone(
        title="Nắm vững cấu trúc Tài sản và Nguồn vốn & Lập báo cáo tài chính",
        learning_outcomes=(
            "Giải thích phương trình kế toán và định khoản 10 nghiệp vụ kinh tế",
            "Lập báo cáo tài chính theo Chuẩn mực kế toán Việt Nam (Thông tư 200)",
        ),
    )
    decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=StubLLMAdapter(),
        knowledge_base=repo,
    )
    prefetched = await decomposer._prefetch_resources_for_milestones([m_acc], goal_title=goal_title)
    res_list = prefetched[m_acc.id]
    assert len(res_list) >= 3
    urls = [r.url for r in res_list]
    assert all(not any(bad in u for bad in _FORBIDDEN_IT_SUBSTRINGS) for u in urls)
    # Contains both international authoritative and official Vietnamese accounting sources
    assert any(
        dom in u
        for u in urls
        for dom in ("accountingcoach.com", "ifrs.org", "corporatefinanceinstitute.com")
    )
    assert any(dom in u for u in urls for dom in ("mof.gov.vn", "gdt.gov.vn", "vbpl.vn"))

    # Even if a KB returns poisoned IT hits, _filter_relevant_kb_hits strips them all
    poisoned_decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=StubLLMAdapter(),
        knowledge_base=_PoisonedITKnowledgeBase(),  # type: ignore[arg-type]
    )
    poisoned_prefetched = await poisoned_decomposer._prefetch_resources_for_milestones(
        [m_acc], goal_title=goal_title
    )
    assert poisoned_prefetched[m_acc.id]
    assert all(
        not any(bad in r.url for bad in _FORBIDDEN_IT_SUBSTRINGS)
        for r in poisoned_prefetched[m_acc.id]
    )


# ---------------------------------------------------------------------------
# 3. All 4 Core Non-IT Domains Catalog Coverage & Allowlist Integrity
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("goal_query", "expected_domain", "expected_host_substrings"),
    [
        (
            "Tự học Kế toán quản trị và phân tích báo cáo tài chính theo Thông tư 200",
            "accounting-finance",
            ("accountingcoach.com", "corporatefinanceinstitute.com", "mof.gov.vn"),
        ),
        (
            "Chiến lược Digital Marketing, SEO và xây dựng thương hiệu thương mại điện tử",
            "marketing",
            ("skillshop.withgoogle.com", "academy.hubspot.com", "developers.google.com"),
        ),
        (
            "Học thiết kế giao diện UI/UX, Wireframe và Design System với Figma",
            "design",
            ("help.figma.com", "nngroup.com", "m3.material.io"),
        ),
        (
            "Quản trị dự án Agile Scrum theo chuẩn PMBOK và quản trị kinh doanh khởi nghiệp",
            "business-management",
            ("pmi.org", "atlassian.com", "scrumguides.org"),
        ),
    ],
)
@pytest.mark.asyncio
async def test_four_core_non_it_domains_discover_verified_catalog_resources(
    goal_query: str,
    expected_domain: str,
    expected_host_substrings: tuple[str, ...],
) -> None:
    assert expected_domain in KNOWN_CATALOG_DOMAINS
    assert expected_domain in infer_domain_context(goal_query)

    curated = discover_curated_official_resources(query=goal_query, limit=8)
    assert len(curated) >= 3
    assert all(r.domain == expected_domain for r in curated)
    assert all(validate_official_resource_url(r.url) for r in curated)
    curated_urls = [r.url for r in curated]
    for host in expected_host_substrings:
        assert any(host in u for u in curated_urls), f"Expected {host} in {curated_urls}"

    repo = InMemoryKnowledgeBaseRepository()
    kb_hits = await repo.get_learning_resources_and_guidance(query=goal_query, limit=8)
    assert len(kb_hits) >= 2
    assert all(r.domain == expected_domain for r in kb_hits)


def test_design_domain_query_does_not_leak_system_design_resources() -> None:
    repo = InMemoryKnowledgeBaseRepository()
    # Explicit domain="design" must NOT match domain="system-design" via substring
    import asyncio

    results = asyncio.run(
        repo.get_learning_resources_and_guidance(query="Figma UI/UX", domain="design", limit=10)
    )
    assert results
    assert all(r.domain == "design" for r in results)
    assert all(r.domain != "system-design" for r in results)


def test_all_seed_and_curated_resources_are_valid_https_and_linked_to_concepts() -> None:
    seed_concept_ids = {c.concept_id for c in VERIFIED_SEED_CONCEPTS}
    for r in VERIFIED_SEED_RESOURCES:
        assert r.url.startswith("https://")
        assert r.concept_id in seed_concept_ids
        assert r.domain in KNOWN_CATALOG_DOMAINS

    for triggers, r in _CURATED_TOPIC_ENTRIES:
        assert triggers
        assert validate_official_resource_url(r.url), f"Invalid curated URL: {r.url}"
        assert r.domain in KNOWN_CATALOG_DOMAINS


# ---------------------------------------------------------------------------
# 4. Uncataloged Non-IT Goals Return [] from Tier 1 (Zero IT Leakage)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("goal_title", "milestone_title", "task_title"),
    [
        (
            "Ôn thi tiếng Nhật JLPT N3 - Ngữ pháp và đọc hiểu",
            "Lập kế hoạch ôn tập ngữ pháp và chuẩn hóa từ vựng N3",
            "Lập bảng tổng hợp mẫu ngữ pháp trình độ N3 và luyện đọc hiểu",
        ),
        (
            "Học làm gốm thủ công truyền thống",
            "Chuẩn bị đất sét, tạo hình bàn xoay và tráng men",
            "Thực hành chuẩn hóa kỹ thuật vuốt gốm và lập lịch nung lò",
        ),
        (
            "Tìm hiểu Luật hàng hải quốc tế và vận tải biển",
            "Quy trình lập vận đơn đường biển theo chuẩn mực quốc tế",
            "Phân tích hàm ý pháp lý trong hợp đồng thuê tàu chuyến",
        ),
    ],
)
@pytest.mark.asyncio
async def test_uncataloged_non_it_goals_return_empty_from_tier1_with_zero_leakage(
    goal_title: str,
    milestone_title: str,
    task_title: str,
) -> None:
    assert infer_domain_context(f"{goal_title} {milestone_title} {task_title}") == set()

    repo = InMemoryKnowledgeBaseRepository()
    kb_hits = await repo.get_learning_resources_and_guidance(
        query=f"{goal_title} {milestone_title} {task_title}",
        limit=10,
    )
    assert kb_hits == []

    curated_hits = discover_curated_official_resources(
        query=f"{goal_title} {milestone_title} {task_title}",
        limit=8,
    )
    assert curated_hits == []

    task = {
        "task_id": "T1",
        "title": task_title,
        "learning_objective": f"Hoàn thành {milestone_title}",
        "description": f"Thực hành {task_title}",
        "concept_ids": [],
    }
    fallback_hits = match_task_fallback_resources(
        task,
        VERIFIED_SEED_RESOURCES,
        goal_title=goal_title,
        milestone_title=milestone_title,
        limit=3,
    )
    assert fallback_hits == []

    milestone = _make_milestone(title=milestone_title, learning_outcomes=(task_title,))
    for kb_impl in (repo, _PoisonedITKnowledgeBase()):
        decomposer = MilestoneScopedTaskDecomposer(
            llm_provider=StubLLMAdapter(),
            knowledge_base=kb_impl,  # type: ignore[arg-type]
        )
        prefetched = await decomposer._prefetch_resources_for_milestones(
            [milestone], goal_title=goal_title
        )
        assert prefetched[milestone.id] == []

    # Defense-in-depth: even if LLM explicitly outputs an IT resource_id, resolver strips it
    it_res = VERIFIED_SEED_RESOURCES[1]  # Real Python
    resolved = resolve_task_resources_from_tool_results(
        {
            "tasks": [
                {
                    **task,
                    "resource_ids": [it_res.resource_id],
                }
            ]
        },
        [it_res],
        strict=True,
        fallback_on_empty=True,
        goal_title=goal_title,
        milestone_title=milestone_title,
    )
    assert resolved["tasks"][0]["learning_resources"] == []
    assert resolved["tasks"][0]["resource_ids"] == []


# ---------------------------------------------------------------------------
# 5. Learner RAG & Tier 2 Grounded Resources Preserved for Uncataloged Goals
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_learner_rag_and_grounded_resources_pass_through_for_uncataloged_non_it_goals() -> (
    None
):
    now = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
    uid = uuid7()
    gid = uuid7()
    goal_title = "Ôn thi tiếng Nhật JLPT N3 - Ngữ pháp và đọc hiểu"
    milestone = _make_milestone(
        title="Ngữ pháp trung cấp JLPT N3 & Đọc hiểu đoạn văn",
        learning_outcomes=("Hoàn thành 50 mẫu ngữ pháp JLPT N3",),
    )

    learner_pdf = KnowledgeSource(
        id=uuid7(),
        user_id=uid,
        goal_id=gid,
        source_type=KnowledgeSourceType.PDF,
        title="Sổ tay Ngữ pháp JLPT N3 Shinkanzen Master",
        source_uri="/tmp/focusflow/shinkanzen-n3.pdf",
        content_hash="hash-n3-pdf",
        ingestion_status=KnowledgeIngestionStatus.INDEXED,
        chunk_count=12,
        provenance_metadata={"original_filename": "shinkanzen-n3.pdf"},
        error_detail=None,
        created_at=now,
        updated_at=now,
    )
    learner_lr = knowledge_source_to_learning_resource(learner_pdf)
    assert learner_lr is not None
    assert learner_lr.domain == "learner-material"

    grounded_n3 = LearningResource(
        resource_id="grounded_jlpt_n3_01",
        title="JLPT Sensei: N3 Grammar List & Reading Practice",
        url="https://jlptsensei.com/jlpt-n3-grammar-list/",
        type="TUTORIAL",
        description="Tài liệu học tập đã xác thực từ tìm kiếm cho: JLPT N3",
        domain="jlptsensei.com",
        concept_id="",
    )

    # 1) Decomposer prefetch keeps learner RAG resource while blocking IT KB noise
    decomposer = MilestoneScopedTaskDecomposer(
        llm_provider=StubLLMAdapter(),
        knowledge_base=_PoisonedITKnowledgeBase(),  # type: ignore[arg-type]
        knowledge_source_repo=_FakeKnowledgeSourceRepo([learner_pdf]),  # type: ignore[arg-type]
        user_id=uid,
        goal_id=gid,
    )
    prefetched = await decomposer._prefetch_resources_for_milestones(
        [milestone],
        goal_title=goal_title,
        indexed_sources=[learner_pdf],
    )
    assert len(prefetched[milestone.id]) == 1
    assert prefetched[milestone.id][0].resource_id == learner_lr.resource_id
    assert prefetched[milestone.id][0].domain == "learner-material"

    # 2) Fallback matcher preserves BOTH learner-material and Tier 2 grounded resource, rejects IT
    task = {
        "task_id": "T1",
        "title": "Luyện tập ngữ pháp JLPT N3 bài 1",
        "learning_objective": "Ghi nhớ cấu trúc ngữ pháp JLPT N3 và đọc hiểu câu mẫu",
        "description": "Làm bài tập ngữ pháp và đọc hiểu JLPT N3.",
        "concept_ids": [],
    }
    pool = [learner_lr, grounded_n3, *VERIFIED_SEED_RESOURCES]
    matched = match_task_fallback_resources(
        task,
        pool,
        goal_title=goal_title,
        milestone_title=milestone.title,
        limit=3,
    )
    matched_ids = {item["resource_id"] for item in matched}
    assert learner_lr.resource_id in matched_ids
    assert grounded_n3.resource_id in matched_ids
    assert all(not any(bad in item["url"] for bad in _FORBIDDEN_IT_SUBSTRINGS) for item in matched)

    # 3) Resolver preserves LLM-selected learner-material and grounded_ resources
    resolved = resolve_task_resources_from_tool_results(
        {
            "tasks": [
                {
                    **task,
                    "resource_ids": [learner_lr.resource_id, grounded_n3.resource_id],
                }
            ]
        },
        [learner_lr, grounded_n3],
        strict=True,
        fallback_on_empty=True,
        goal_title=goal_title,
        milestone_title=milestone.title,
    )
    resolved_ids = {r["resource_id"] for r in resolved["tasks"][0]["learning_resources"]}
    assert resolved_ids == {learner_lr.resource_id, grounded_n3.resource_id}


# ---------------------------------------------------------------------------
# 6. Cross-Domain Goal & Existing IT / English Regression Checks
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cross_domain_goal_allows_both_python_and_accounting_finance() -> None:
    goal_title = "Python cho phân tích tài chính"
    domains = infer_domain_context(goal_title)
    assert domains == {"python", "accounting-finance"}

    repo = InMemoryKnowledgeBaseRepository()
    kb_hits = await repo.get_learning_resources_and_guidance(
        query="Python cho phân tích tài chính và báo cáo tài chính",
        limit=10,
    )
    hit_domains = {r.domain for r in kb_hits}
    assert "python" in hit_domains
    assert "accounting-finance" in hit_domains
    assert hit_domains <= {"python", "accounting-finance"}

    curated_hits = discover_curated_official_resources(
        query="Python cho phân tích tài chính và báo cáo tài chính",
        limit=10,
    )
    curated_domains = {r.domain for r in curated_hits}
    assert "python" in curated_domains
    assert "accounting-finance" in curated_domains
    assert curated_domains <= {"python", "accounting-finance"}


@pytest.mark.asyncio
async def test_existing_it_and_english_goals_have_zero_regression() -> None:
    repo = InMemoryKnowledgeBaseRepository()

    py_hits = await repo.get_learning_resources_and_guidance(
        query="Lập trình Python asyncio và pytest", limit=6
    )
    assert any("python.org" in r.url or "realpython.com" in r.url for r in py_hits)
    assert all(r.domain != "accounting-finance" for r in py_hits)

    pg_hits = await repo.get_learning_resources_and_guidance(
        query="PostgreSQL indexing và SQLAlchemy", limit=6
    )
    assert any("postgresqltutorial.com" in r.url or "sqlalchemy.org" in r.url for r in pg_hits)

    fe_hits = await repo.get_learning_resources_and_guidance(
        query="Angular Signals và TypeScript strict mode", limit=6
    )
    assert any("angular.dev" in r.url or "typescriptlang.org" in r.url for r in fe_hits)

    eng_hits = await repo.get_learning_resources_and_guidance(
        query="Luyện thi IELTS Academic Writing", limit=6
    )
    assert any("ielts.org" in r.url or "britishcouncil.org" in r.url for r in eng_hits)


def test_task_decomposer_skill_explicitly_forbids_forcing_off_topic_resources() -> None:
    instruction = TASK_DECOMPOSER_SKILL.system_instruction
    assert "[PREFETCHED_LEARNING_RESOURCES]" in instruction
    assert "resource_ids: []" in instruction


# ---------------------------------------------------------------------------
# 7. Code Review Regression Tests (VBPL reverse leak, .html URLs, search_concepts, prototype)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_database_query_does_not_reverse_leak_vbpl_accounting_resource() -> None:
    repo = InMemoryKnowledgeBaseRepository()
    db_hits = await repo.get_learning_resources_and_guidance(
        query="Thiết kế cơ sở dữ liệu quan hệ",
        limit=10,
    )
    assert db_hits
    assert all("vbpl.vn" not in r.url for r in db_hits)
    assert all(r.domain != "accounting-finance" for r in db_hits)

    curated_db = discover_curated_official_resources(
        query="Thiết kế cơ sở dữ liệu quan hệ",
        limit=10,
    )
    assert all("vbpl.vn" not in r.url for r in curated_db)
    assert all(r.domain != "accounting-finance" for r in curated_db)


def test_html_url_extensions_do_not_infer_frontend_or_block_grounded_accounting_pages() -> None:
    # 1. scrum-guide.html must NOT infer "frontend"
    scrum_domains = infer_domain_context("https://www.scrumguides.org/scrum-guide.html")
    assert "frontend" not in scrum_domains
    assert scrum_domains == {"business-management"}

    # 2. Explicit catalog domain is trusted without widening from incidental substrings
    explicit_doms = resolve_resource_domains(
        domain="accounting-finance",
        title="Cổng Văn bản Pháp luật Quốc gia (VBPL) & cơ sở dữ liệu văn bản",
        concept_id="acc-vn-standards-tax",
        url="https://vbpl.vn/index.html",
    )
    assert explicit_doms == {"accounting-finance"}

    # 3. Tier 2 grounded .html accounting page must NOT infer "frontend" and must pass on accounting goal
    grounded_html = LearningResource(
        resource_id="grounded_acc_html_01",
        title="Bảng cân đối kế toán và chuẩn mực VAS",
        url="https://tapchitaichinh.example.org/bang-can-doi-ke-toan.html",
        type="DOCS",
        description="Tài liệu học tập đã xác thực từ tìm kiếm cho: Bảng cân đối kế toán",
        domain="tapchitaichinh.example.org",
        concept_id="",
    )
    grounded_domains = resolve_resource_domains(
        domain=grounded_html.domain,
        title=grounded_html.title,
        concept_id=grounded_html.concept_id,
        url=grounded_html.url,
    )
    assert "frontend" not in grounded_domains
    assert grounded_domains == {"accounting-finance"}

    task = {
        "task_id": "T-ACC-HTML",
        "title": "Đọc hiểu Bảng cân đối kế toán theo chuẩn mực VAS",
        "learning_objective": "Phân tích tài sản và nguồn vốn trên bảng cân đối kế toán",
        "description": "Thực hành phân loại khoản mục báo cáo tài chính.",
        "concept_ids": [],
    }
    matched = match_task_fallback_resources(
        task,
        [grounded_html],
        goal_title="Tự học Kế toán quản trị và phân tích báo cáo tài chính cơ bản",
        milestone_title="Bảng cân đối kế toán",
        limit=3,
    )
    assert [m["resource_id"] for m in matched] == ["grounded_acc_html_01"]

    # Also verify untagged .html URL with no other domain keywords infers set() (not frontend)
    generic_html = LearningResource(
        resource_id="grounded_generic_html_01",
        title="Hướng dẫn thực hành nghiệp vụ sổ sách",
        url="https://accounting-portal.example.org/guide.html",
        type="DOCS",
        description="Tài liệu tham khảo trực tuyến",
        domain="accounting-portal.example.org",
        concept_id="",
    )
    assert "frontend" not in infer_domain_context(generic_html.url)
    resolved = resolve_task_resources_from_tool_results(
        {"tasks": [{**task, "resource_ids": [grounded_html.resource_id]}]},
        [grounded_html],
        strict=True,
        fallback_on_empty=True,
        goal_title="Tự học Kế toán quản trị",
        milestone_title="Bảng cân đối kế toán",
    )
    assert [r["resource_id"] for r in resolved["tasks"][0]["learning_resources"]] == [
        "grounded_acc_html_01"
    ]


@pytest.mark.asyncio
async def test_search_concepts_with_domain_design_does_not_leak_system_design() -> None:
    repo = InMemoryKnowledgeBaseRepository()
    concepts = await repo.search_concepts(query="design", domain="design", limit=10)
    assert concepts
    concept_ids = {c.concept_id for c in concepts}
    assert all(c.domain == "design" for c in concepts)
    assert "sys-caching-redis-queues" not in concept_ids
    assert "sys-hexagonal-modular-monolith" not in concept_ids
    assert "sys-transactional-outbox-sse" not in concept_ids


@pytest.mark.asyncio
async def test_javascript_prototype_query_does_not_infer_design_or_return_figma() -> None:
    query = "Học JavaScript prototype và closure"
    inferred = infer_domain_context(query)
    assert inferred == {"frontend"}
    assert "design" not in inferred

    repo = InMemoryKnowledgeBaseRepository()
    kb_hits = await repo.get_learning_resources_and_guidance(query=query, limit=10)
    assert kb_hits
    assert all("figma.com" not in r.url for r in kb_hits)
    assert all(r.domain != "design" for r in kb_hits)

    curated_hits = discover_curated_official_resources(query=query, limit=10)
    assert curated_hits
    assert all("figma.com" not in r.url for r in curated_hits)
    assert all(r.domain != "design" for r in curated_hits)
