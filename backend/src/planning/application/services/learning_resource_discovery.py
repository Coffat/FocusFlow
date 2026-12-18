"""Deterministic official-documentation discovery, URL validation, and learner-material grounding."""

from __future__ import annotations

import ipaddress
import re
import time
from collections.abc import Sequence
from typing import Any, Protocol, runtime_checkable
from urllib.parse import urlsplit, urlunsplit

from src.planning.application.knowledge.safe_url_fetcher import SafeUrlFetcher, UnsafeUrlError
from src.planning.domain.models.knowledge_concept import LearningResource
from src.planning.domain.models.knowledge_source import (
    KnowledgeIngestionStatus,
    KnowledgeSource,
    KnowledgeSourceType,
)
from src.shared_kernel.config import get_settings


@runtime_checkable
class GroundedResourceDiscoveryPort(Protocol):
    """Hexagonal port for Tier 2 grounded web-search learning resource discovery."""

    async def discover_for_milestone(
        self,
        *,
        goal_title: str,
        milestone_title: str,
        concepts: Sequence[str],
        limit: int = 6,
    ) -> list[LearningResource]: ...


OFFICIAL_DOC_ALLOWLIST_DOMAINS: frozenset[str] = frozenset(
    {
        # Python ecosystem
        "docs.python.org",
        "peps.python.org",
        "packaging.python.org",
        "docs.pytest.org",
        "mypy.readthedocs.io",
        "docs.astral.sh",
        "pip.pypa.io",
        "realpython.com",
        "fastapi.tiangolo.com",
        "docs.pydantic.dev",
        "docs.djangoproject.com",
        "django-rest-framework.org",
        "www.django-rest-framework.org",
        "python-httpx.org",
        "www.python-httpx.org",
        "requests.readthedocs.io",
        "beautiful-soup-4.readthedocs.io",
        # Databases & ORM
        "docs.sqlalchemy.org",
        "alembic.sqlalchemy.org",
        "postgresql.org",
        "www.postgresql.org",
        "postgresqltutorial.com",
        "www.postgresqltutorial.com",
        "redis.io",
        # Web / Frontend / Backend
        "developer.mozilla.org",
        "angular.dev",
        "primeng.org",
        "tailwindcss.com",
        "typescriptlang.org",
        "www.typescriptlang.org",
        "react.dev",
        "nextjs.org",
        "vuejs.org",
        "nodejs.org",
        "expressjs.com",
        "docs.nestjs.com",
        "swagger.io",
        "graphql.org",
        "grpc.io",
        # Go / Rust / Java / C++ / Mobile
        "go.dev",
        "pkg.go.dev",
        "doc.rust-lang.org",
        "rust-lang.org",
        "www.rust-lang.org",
        "tokio.rs",
        "docs.oracle.com",
        "docs.spring.io",
        "spring.io",
        "docs.flutter.dev",
        "en.cppreference.com",
        # Infra / DevOps / Cloud / Linux
        "kubernetes.io",
        "ebpf.io",
        "docs.kernel.org",
        "www.gnu.org",
        "gnu.org",
        "kafka.apache.org",
        "docs.docker.com",
        "docs.aws.amazon.com",
        "aws.amazon.com",
        "learn.microsoft.com",
        "developer.hashicorp.com",
        "prometheus.io",
        "grafana.com",
        "git-scm.com",
        "docs.github.com",
        "docs.gitlab.com",
        # CS / System Design / Security
        "owasp.org",
        "cheatsheetseries.owasp.org",
        "leetcode.com",
        "neetcode.io",
        "cp-algorithms.com",
        "microservices.io",
        "martinfowler.com",
        # Data Science / AI / ML / LLM
        "numpy.org",
        "pandas.pydata.org",
        "scikit-learn.org",
        "pytorch.org",
        "ai.google.dev",
        "developers.google.com",
        "huggingface.co",
        "platform.openai.com",
        # English / IELTS / Academic Writing
        "ielts.org",
        "learnenglish.britishcouncil.org",
        "www.cambridgeenglish.org",
        "cambridgeenglish.org",
        "owl.purdue.edu",
        # Accounting & Finance (International + Vietnam Official)
        "accountingcoach.com",
        "www.accountingcoach.com",
        "ifrs.org",
        "www.ifrs.org",
        "corporatefinanceinstitute.com",
        "www.corporatefinanceinstitute.com",
        "investopedia.com",
        "www.investopedia.com",
        "mof.gov.vn",
        "www.mof.gov.vn",
        "gdt.gov.vn",
        "www.gdt.gov.vn",
        "vbpl.vn",
        "www.vbpl.vn",
        # Digital Marketing & Branding (International + Vietnam Official)
        "skillshop.withgoogle.com",
        "academy.hubspot.com",
        "thinkwithgoogle.com",
        "www.thinkwithgoogle.com",
        "idea.gov.vn",
        "www.idea.gov.vn",
        # UI/UX & Graphic Design
        "help.figma.com",
        "nngroup.com",
        "www.nngroup.com",
        "m3.material.io",
        "developer.apple.com",
        # Business, Management & Project Management (International + Vietnam Official)
        "pmi.org",
        "www.pmi.org",
        "atlassian.com",
        "www.atlassian.com",
        "scrumguides.org",
        "www.scrumguides.org",
        "hbr.org",
        "www.hbr.org",
        "dangkykinhdoanh.gov.vn",
        "www.dangkykinhdoanh.gov.vn",
        # General reputable reference
        "youtube.com",
        "www.youtube.com",
        "oreilly.com",
        "www.oreilly.com",
    }
)

_STOPWORDS: frozenset[str] = frozenset(
    {
        # English function & generic doc boilerplate words
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "basics",
        "be",
        "by",
        "complete",
        "docs",
        "documentation",
        "for",
        "from",
        "fundamentals",
        "getting",
        "guide",
        "handbook",
        "how",
        "in",
        "into",
        "introduction",
        "is",
        "it",
        "manual",
        "modern",
        "of",
        "official",
        "on",
        "or",
        "overview",
        "practical",
        "reference",
        "started",
        "the",
        "to",
        "tutorial",
        "using",
        "with",
        # Vietnamese function & generic academic/work unigrams
        "bài",
        "bản",
        "bảng",
        "báo",
        "bằng",
        "các",
        "cách",
        "cáo",
        "cao",
        "cẩm",
        "cấu",
        "chi",
        "chính",
        "cho",
        "chuẩn",
        "chuyên",
        "chứng",
        "chương",
        "cơ",
        "công",
        "cột",
        "của",
        "dẫn",
        "dạng",
        "dòng",
        "dữ",
        "dụng",
        "dựng",
        "dưới",
        "đại",
        "để",
        "đến",
        "dõi",
        "được",
        "dung",
        "giữa",
        "giúp",
        "hàm",
        "hành",
        "hệ",
        "hiện",
        "hiểu",
        "hình",
        "hóa",
        "học",
        "hướng",
        "kết",
        "khảo",
        "khi",
        "không",
        "kiểm",
        "kiến",
        "làm",
        "lập",
        "liệu",
        "luyện",
        "lý",
        "mô",
        "mới",
        "một",
        "mục",
        "nắm",
        "nang",
        "nâng",
        "nền",
        "người",
        "nguyên",
        "nhiệm",
        "nội",
        "ôn",
        "phân",
        "phần",
        "pháp",
        "phương",
        "qua",
        "quả",
        "quản",
        "quan",
        "quy",
        "sâu",
        "sau",
        "sở",
        "sử",
        "tắc",
        "tái",
        "tài",
        "tảng",
        "tập",
        "tham",
        "thành",
        "thạo",
        "theo",
        "thi",
        "thống",
        "thực",
        "thức",
        "tích",
        "tiết",
        "tiêu",
        "tìm",
        "tối",
        "tổng",
        "trên",
        "trình",
        "trong",
        "trúc",
        "từ",
        "ứng",
        "ưu",
        "và",
        "về",
        "việc",
        "với",
        "vụ",
        "vững",
        "xây",
        "xử",
    }
)

KNOWN_CATALOG_DOMAINS: frozenset[str] = frozenset(
    {
        "python",
        "backend",
        "databases",
        "frontend",
        "machine-learning",
        "dsa",
        "computer-science",
        "system-design",
        "distributed-systems",
        "devops",
        "kubernetes",
        "ebpf",
        "go",
        "rust",
        "java",
        "security",
        "cloud",
        "english",
        "mobile",
        "systems",
        # Core non-IT domains
        "accounting-finance",
        "marketing",
        "design",
        "business-management",
    }
)

_DOMAIN_INFERENCE_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "databases",
        (
            "postgresql",
            "postgres",
            "mysql",
            "sqlite",
            "sql",
            "database",
            "databases",
            "cơ sở dữ liệu",
            "acid",
            "deadlock",
            "mvcc",
            "wal",
            "isolation level",
            "b-tree",
            "btree",
            "explain analyze",
            "pgvector",
            "3nf",
            "relational modeling",
            "db-postgresql",
            "db-sqlalchemy",
            "sql-relational",
            "sqlalchemy",
            "alembic",
        ),
    ),
    (
        "python",
        (
            "python",
            "asyncio",
            "pytest",
            "pydantic",
            "fastapi",
            "django",
            "drf",
            "mypy",
            "type hints",
            "unittest",
            "virtualenv",
            "venv",
            "pyproject.toml",
            "dataclasses",
            "dataclass",
            "fluent python",
            "httpx",
            "beautifulsoup",
            "py-syntax",
            "py-control",
            "py-collections",
            "py-oop",
            "py-async",
            "py-basics",
            "py-data",
            "py-typing",
            "py-testing",
            "py-packaging",
            "py-http",
        ),
    ),
    (
        "machine-learning",
        (
            "machine learning",
            "deep learning",
            "học máy",
            "pandas",
            "dataframe",
            "numpy",
            "ndarray",
            "scikit-learn",
            "sklearn",
            "pytorch",
            "neural network",
            "huggingface",
            "hugging face",
            "transformers",
            "gemini api",
            "llm",
            "rag",
            "ml-math",
            "ml-supervised",
            "ml-deep",
            "ai-llm",
        ),
    ),
    (
        "frontend",
        (
            "angular",
            "react",
            "reactjs",
            "nextjs",
            "next.js",
            "vue",
            "vuejs",
            "typescript",
            "javascript",
            "tailwind",
            "tailwindcss",
            "primeng",
            "html",
            "css",
            "frontend",
            "rxjs",
            "zoneless",
            "fe-angular",
            "fe-react",
            "fe-css",
            "js-es6",
            "ts-type",
            "ts-strict",
            "angular-standalone",
            "angular-routing",
        ),
    ),
    (
        "backend",
        (
            "backend",
            "rest api",
            "restful",
            "openapi",
            "swagger",
            "graphql",
            "grpc",
            "nestjs",
            "express",
            "expressjs",
            "nodejs",
            "node.js",
            "http",
            "fastapi",
            "django",
            "drf",
            "jwt",
        ),
    ),
    (
        "ebpf",
        ("ebpf", "bpf", "xdp", "cilium", "libbpf", "kprobe", "tracepoint"),
    ),
    (
        "kubernetes",
        ("kubernetes", "k8s", "kubectl", "helm", "ingress", "cni"),
    ),
    (
        "devops",
        (
            "docker",
            "dockerfile",
            "docker compose",
            "ci/cd",
            "cicd",
            "github actions",
            "gitlab ci",
            "terraform",
            "prometheus",
            "grafana",
            "bash",
            "linux",
            "git",
            "devops",
        ),
    ),
    (
        "cloud",
        (
            "aws",
            "amazon web services",
            "well-architected",
            "iam",
            "vpc",
            "ec2",
            "s3",
            "lambda",
            "cloud",
        ),
    ),
    (
        "distributed-systems",
        (
            "kafka",
            "apache kafka",
            "distributed systems",
            "consensus",
            "raft",
            "paxos",
            "event streaming",
            "cqrs",
            "event sourcing",
            "saga",
        ),
    ),
    (
        "system-design",
        (
            "system design",
            "hexagonal",
            "modular monolith",
            "clean architecture",
            "outbox",
            "transactional outbox",
            "redis",
            "caching",
            "ddd",
        ),
    ),
    (
        "dsa",
        (
            "dsa",
            "algorithms",
            "data structures",
            "thuật toán",
            "cấu trúc dữ liệu",
            "leetcode",
            "neetcode",
            "cp-algorithms",
            "dynamic programming",
            "dijkstra",
            "topological sort",
            "two pointers",
            "sliding window",
            "binary search",
        ),
    ),
    (
        "go",
        ("golang", "goroutine", "goroutines", "go.dev", "tour of go", "effective go", "go modules"),
    ),
    (
        "rust",
        ("rust", "rustlang", "cargo", "borrow checker", "tokio", "lifetimes"),
    ),
    (
        "java",
        ("java", "spring boot", "spring security", "hibernate", "jpa", "jvm", "maven", "gradle"),
    ),
    (
        "security",
        ("owasp", "xss", "sql injection", "csrf", "ssrf", "idor", "appsec", "bảo mật", "security"),
    ),
    (
        "english",
        (
            "ielts",
            "academic english",
            "british council",
            "cambridge english",
            "toefl",
            "toeic",
            "tiếng anh",
            "english",
        ),
    ),
    (
        "mobile",
        ("flutter", "dart", "swiftui", "kotlin", "android", "ios"),
    ),
    (
        "systems",
        ("c++", "cpp", "stl"),
    ),
    (
        "accounting-finance",
        (
            "kế toán",
            "kế toán quản trị",
            "kế toán tài chính",
            "kế toán thuế",
            "phương trình kế toán",
            "bảng cân đối kế toán",
            "báo cáo tài chính",
            "phân tích báo cáo tài chính",
            "phân tích tài chính",
            "báo cáo kết quả kinh doanh",
            "báo cáo lưu chuyển tiền tệ",
            "lưu chuyển tiền tệ",
            "định khoản",
            "bút toán",
            "hạch toán",
            "chuẩn mực kế toán",
            "tài sản và nguồn vốn",
            "thông tư 200",
            "thông tư 133",
            "luật kế toán",
            "sổ cái",
            "nhật ký chung",
            "kiểm toán",
            "tài chính doanh nghiệp",
            "thuế gtgt",
            "thuế tndn",
            "thuế tncn",
            "khấu hao",
            "chi phí giá thành",
            "accounting",
            "financial accounting",
            "managerial accounting",
            "bookkeeping",
            "balance sheet",
            "income statement",
            "cash flow",
            "financial statements",
            "financial analysis",
            "corporate finance",
            "ifrs",
            "gaap",
            "vas",
            "acc-fundamentals",
            "acc-financial-statements",
            "acc-managerial-analysis",
            "acc-vn-standards-tax",
        ),
    ),
    (
        "marketing",
        (
            "marketing",
            "digital marketing",
            "tiếp thị",
            "tiếp thị số",
            "branding",
            "thương hiệu",
            "xây dựng thương hiệu",
            "seo",
            "sem",
            "google ads",
            "facebook ads",
            "meta ads",
            "content marketing",
            "email marketing",
            "social media marketing",
            "performance marketing",
            "inbound marketing",
            "growth marketing",
            "phễu marketing",
            "marketing funnel",
            "chuyển đổi khách hàng",
            "khách hàng mục tiêu",
            "chân dung khách hàng",
            "thương mại điện tử",
            "ecommerce",
            "e-commerce",
            "mkt-digital-fundamentals",
            "mkt-seo-content",
            "mkt-branding-analytics",
        ),
    ),
    (
        "design",
        (
            "ui/ux",
            "ui ux",
            "ux design",
            "ui design",
            "ux research",
            "thiết kế giao diện",
            "thiết kế trải nghiệm",
            "thiết kế đồ họa",
            "graphic design",
            "visual design",
            "product design",
            "interaction design",
            "design system",
            "hệ thống thiết kế",
            "figma",
            "wireframe",
            "wireframing",
            "prototyping",
            "ui prototype",
            "ux prototype",
            "figma prototype",
            "interactive prototype",
            "usability testing",
            "kiểm thử khả dụng",
            "material design",
            "human interface guidelines",
            "typography",
            "color theory",
            "bố cục thiết kế",
            "des-uiux-fundamentals",
            "des-figma-prototyping",
            "des-usability-systems",
        ),
    ),
    (
        "business-management",
        (
            "quản trị kinh doanh",
            "quản trị dự án",
            "quản lý dự án",
            "quản trị nhân sự",
            "quản trị vận hành",
            "quản trị chiến lược",
            "chiến lược kinh doanh",
            "khởi nghiệp",
            "lập kế hoạch kinh doanh",
            "mô hình kinh doanh",
            "business model",
            "project management",
            "pmbok",
            "pmp",
            "pmi",
            "agile",
            "scrum",
            "scrum master",
            "product management",
            "product owner",
            "kanban",
            "okr",
            "kpi",
            "stakeholder management",
            "quản lý rủi ro dự án",
            "đăng ký doanh nghiệp",
            "doanh nghiệp khởi nghiệp",
            "business administration",
            "leadership",
            "kỹ năng lãnh đạo",
            "biz-project-management",
            "biz-agile-scrum",
            "biz-strategy-operations",
        ),
    ),
)

_COMPATIBLE_DOMAIN_MAP: dict[str, frozenset[str]] = {
    "dsa": frozenset({"dsa", "computer-science"}),
    "computer-science": frozenset({"dsa", "computer-science"}),
    "distributed-systems": frozenset({"distributed-systems", "system-design"}),
    "system-design": frozenset({"distributed-systems", "system-design"}),
    "kubernetes": frozenset({"kubernetes", "devops"}),
    "devops": frozenset({"kubernetes", "devops", "cloud"}),
    "cloud": frozenset({"cloud", "devops"}),
    "ebpf": frozenset({"ebpf", "systems"}),
    "systems": frozenset({"systems", "ebpf"}),
    "accounting-finance": frozenset({"accounting-finance", "accounting", "finance"}),
    "accounting": frozenset({"accounting-finance", "accounting", "finance"}),
    "finance": frozenset({"accounting-finance", "accounting", "finance"}),
    "marketing": frozenset({"marketing", "digital-marketing", "branding", "seo"}),
    "digital-marketing": frozenset({"marketing", "digital-marketing", "branding", "seo"}),
    "design": frozenset({"design", "ui-ux", "ux", "graphic-design"}),
    "ui-ux": frozenset({"design", "ui-ux", "ux", "graphic-design"}),
    "graphic-design": frozenset({"design", "ui-ux", "ux", "graphic-design"}),
    "business-management": frozenset(
        {"business-management", "business", "management", "project-management"}
    ),
    "business": frozenset({"business-management", "business", "management"}),
    "management": frozenset(
        {"business-management", "business", "management", "project-management"}
    ),
    "project-management": frozenset({"business-management", "management", "project-management"}),
}


_WEB_FILE_EXTENSION_RE = re.compile(
    r"(?<=[a-z0-9_\-/])\.(?:html?|shtml|php|aspx?)(?![a-z0-9à-ỹ])",
    re.IGNORECASE,
)


def _strip_web_file_extensions(text: str) -> str:
    """Strip common web document extensions (e.g. .html, .php) so URLs do not spuriously infer frontend/backend."""
    return _WEB_FILE_EXTENSION_RE.sub("", text)


def infer_domain_context(text: str) -> set[str]:
    """Deterministically infer canonical learning domains mentioned in query/title/concept text."""
    lowered = _strip_web_file_extensions((text or "").strip().lower())
    if not lowered:
        return set()
    inferred: set[str] = set()
    for domain_name, keywords in _DOMAIN_INFERENCE_KEYWORDS:
        if any(_matches_phrase_boundary(lowered, kw) for kw in keywords):
            inferred.add(domain_name)
    return inferred


def resolve_resource_domains(
    *,
    domain: str = "",
    title: str = "",
    concept_id: str = "",
    url: str = "",
) -> set[str]:
    """Resolve canonical domain set for a resource, trusting explicit catalog domains.

    When a resource already carries an explicit domain in ``KNOWN_CATALOG_DOMAINS``,
    trust it directly rather than letting incidental title/URL substrings widen it
    into an unrelated specialized domain. Otherwise infer from title, concept_id,
    and URL (with web file extensions stripped).
    """
    r_dom = (domain or "").strip().lower()
    if r_dom in KNOWN_CATALOG_DOMAINS:
        return {r_dom}
    return infer_domain_context(f"{title} {concept_id} {url}")


def matched_domain_phrases(
    text: str,
    *,
    domains: set[str] | frozenset[str] | None = None,
) -> set[str]:
    """Return canonical domain keywords/phrases from `_DOMAIN_INFERENCE_KEYWORDS` matched in `text`."""
    lowered = _strip_web_file_extensions((text or "").strip().lower())
    if not lowered:
        return set()
    matched: set[str] = set()
    for domain_name, keywords in _DOMAIN_INFERENCE_KEYWORDS:
        if domains is not None and domain_name not in domains:
            continue
        for kw in keywords:
            if _matches_phrase_boundary(lowered, kw):
                matched.add(kw)
    return matched


def domains_compatible(target_domains: set[str], resource_domains: set[str]) -> bool:
    """Return True when resource domains align with target domains (fail-closed for specialized catalog domains)."""
    if not resource_domains:
        return True
    specialized_resource_domains = resource_domains & KNOWN_CATALOG_DOMAINS
    if specialized_resource_domains and not target_domains:
        return False
    if not target_domains:
        return True
    expanded = set(target_domains)
    for dom in target_domains:
        expanded.update(_COMPATIBLE_DOMAIN_MAP.get(dom, ()))
    return bool(expanded & resource_domains)


_URL_HEALTH_CACHE_TTL_SECONDS = 3600.0
_URL_HEALTH_CACHE: dict[str, tuple[float, bool]] = {}


def clear_url_health_cache() -> None:
    """Clear cached live HTTP HEAD verification results (for tests)."""
    _URL_HEALTH_CACHE.clear()


def canonicalize_resource_url(url: str) -> str:
    """Normalize a resource URL for deterministic deduplication across Tier 1 & Tier 2."""
    cleaned = (url or "").strip()
    if not cleaned:
        return ""
    if cleaned.startswith("#"):
        return cleaned
    parsed = urlsplit(cleaned)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not scheme or not host:
        return cleaned.rstrip("/")
    try:
        port = parsed.port
    except ValueError:
        port = None
    default_port = 443 if scheme == "https" else (80 if scheme == "http" else None)
    host_part = f"[{host}]" if ":" in host else host
    netloc = host_part if (port is None or port == default_port) else f"{host_part}:{port}"
    path = parsed.path.rstrip("/")
    return urlunsplit((scheme, netloc, path, parsed.query, ""))


def _is_official_allowlisted_host(hostname: str) -> bool:
    host = hostname.strip().lower().rstrip(".")
    if not host:
        return False
    for allowed in OFFICIAL_DOC_ALLOWLIST_DOMAINS:
        if host == allowed or host.endswith(f".{allowed}"):
            return True
    return False


def _is_private_or_local_host(hostname: str) -> bool:
    host = hostname.strip().lower().rstrip(".")
    if not host or host == "localhost" or host.endswith((".local", ".internal", ".localhost")):
        return True
    try:
        ip = ipaddress.ip_address(host)
        return not ip.is_global
    except ValueError:
        return False


def validate_official_resource_url(url: str) -> bool:
    """Validate that an external documentation URL is HTTPS, non-SSRF, and allowlisted."""
    cleaned = (url or "").strip()
    if not cleaned:
        return False
    parsed = urlsplit(cleaned)
    if parsed.scheme.lower() != "https":
        return False
    try:
        host, _ = SafeUrlFetcher._validate_shape(cleaned)
    except UnsafeUrlError:
        return False
    if _is_private_or_local_host(host):
        return False
    return _is_official_allowlisted_host(host)


async def verify_official_url_live(
    url: str,
    *,
    timeout_seconds: float = 3.0,
) -> bool:
    """Verify live HTTP reachability (with 1h cache) outside test environments."""
    if not validate_official_resource_url(url):
        return False

    settings = get_settings()
    env_name = str(getattr(settings, "environment", "") or "").strip().lower()
    if env_name in {"test", "testing"}:
        return True

    now_mono = time.monotonic()
    cached = _URL_HEALTH_CACHE.get(url)
    if cached is not None and (now_mono - cached[0]) < _URL_HEALTH_CACHE_TTL_SECONDS:
        return cached[1]

    fetcher = SafeUrlFetcher(timeout_seconds=timeout_seconds, max_redirects=2)
    ok = await fetcher.probe_reachable(
        url,
        url_validator=validate_official_resource_url,
        user_agent="FocusFlow-ResourceCheck/1.0",
    )

    if len(_URL_HEALTH_CACHE) >= 512:
        _URL_HEALTH_CACHE.clear()
    _URL_HEALTH_CACHE[url] = (now_mono, ok)
    return ok


def tokenize_meaningful_terms(text: str) -> list[str]:
    """Extract normalized, non-stopword search tokens from query/title text."""
    lowered = (text or "").strip().lower()
    if not lowered:
        return []
    raw_tokens = re.findall(r"[a-z0-9à-ỹ\-\+#\.]+", lowered)
    deduped: list[str] = []
    seen: set[str] = set()
    for tok in raw_tokens:
        cleaned = tok.strip(".-")
        if len(cleaned) < 2 or cleaned in _STOPWORDS:
            continue
        if cleaned not in seen:
            seen.add(cleaned)
            deduped.append(cleaned)
    return deduped


def _matches_phrase_boundary(corpus: str, phrase: str) -> bool:
    p = phrase.strip().lower()
    if not p:
        return False
    escaped = re.escape(p)
    return re.search(rf"(?<![a-z0-9à-ỹ]){escaped}(?![a-z0-9à-ỹ])", corpus) is not None


_CURATED_TOPIC_ENTRIES: tuple[tuple[tuple[str, ...], LearningResource], ...] = (
    # --- Python (Granular) ---
    (
        (
            "python basics",
            "python tutorial",
            "control flow",
            "if else",
            "for loop",
            "while loop",
            "python syntax",
            "python cơ bản",
            "python",
        ),
        LearningResource(
            title="Python Official Tutorial: Control Flow & Functions",
            url="https://docs.python.org/3/tutorial/controlflow.html",
            type="DOCS",
            description="Tài liệu chính thức Python về câu lệnh điều kiện, vòng lặp, định nghĩa hàm và tham số.",
            domain="python",
            concept_id="py-basics-control-flow",
        ),
    ),
    (
        (
            "python introduction",
            "python basics",
            "variables",
            "strings",
            "numbers",
            "python cơ bản",
            "python",
        ),
        LearningResource(
            title="Python Official Tutorial: Informal Introduction to Python",
            url="https://docs.python.org/3/tutorial/introduction.html",
            type="TUTORIAL",
            description="Hướng dẫn nhập môn chính thức Python về kiểu dữ liệu cơ bản, chuỗi, danh sách và REPL.",
            domain="python",
            concept_id="py-basics-control-flow",
        ),
    ),
    (
        (
            "python data structures",
            "list comprehension",
            "dict",
            "dictionary",
            "tuple",
            "set",
            "collections",
            "cấu trúc dữ liệu python",
            "python",
        ),
        LearningResource(
            title="Python Official Documentation: Data Structures",
            url="https://docs.python.org/3/tutorial/datastructures.html",
            type="DOCS",
            description="Tài liệu chính thức về list, tuple, set, dictionary và list comprehension trong Python.",
            domain="python",
            concept_id="py-data-structures",
        ),
    ),
    (
        (
            "collections",
            "defaultdict",
            "counter",
            "deque",
            "namedtuple",
            "python data structures",
        ),
        LearningResource(
            title="Python Standard Library: collections — Container Datatypes",
            url="https://docs.python.org/3/library/collections.html",
            type="DOCS",
            description="Tài liệu chuẩn về deque, Counter, defaultdict, OrderedDict và namedtuple trong Python.",
            domain="python",
            concept_id="py-data-structures",
        ),
    ),
    (
        (
            "python oop",
            "oop",
            "classes",
            "inheritance",
            "polymorphism",
            "dunder",
            "magic methods",
            "lập trình hướng đối tượng",
        ),
        LearningResource(
            title="Python Official Tutorial: Classes & Object-Oriented Programming",
            url="https://docs.python.org/3/tutorial/classes.html",
            type="DOCS",
            description="Hướng dẫn chính thức về class, instance, kế thừa, scope và thuộc tính trong Python.",
            domain="python",
            concept_id="py-oop-classes",
        ),
    ),
    (
        (
            "dataclass",
            "dataclasses",
            "python oop",
            "classes",
            "slots",
            "frozen",
        ),
        LearningResource(
            title="Python Standard Library: dataclasses",
            url="https://docs.python.org/3/library/dataclasses.html",
            type="DOCS",
            description="Tài liệu chính thức sử dụng @dataclass, frozen, slots và field để mô hình hóa dữ liệu sạch.",
            domain="python",
            concept_id="py-oop-classes",
        ),
    ),
    (
        (
            "python oop",
            "object-oriented programming",
            "inheritance",
            "composition",
            "classes",
        ),
        LearningResource(
            title="Real Python: Object-Oriented Programming (OOP) in Python 3",
            url="https://realpython.com/python3-object-oriented-programming/",
            type="TUTORIAL",
            description="Bài hướng dẫn thực hành sâu về OOP, kế thừa, đóng gói và thiết kế class trong Python.",
            domain="python",
            concept_id="py-oop-classes",
        ),
    ),
    (
        (
            "typing",
            "type hints",
            "type annotations",
            "protocol",
            "generics",
            "mypy",
            "static typing",
        ),
        LearningResource(
            title="Python Standard Library: typing — Support for Type Hints",
            url="https://docs.python.org/3/library/typing.html",
            type="DOCS",
            description="Tài liệu chính thức về type hints, Protocol, TypeVar, Generic và Callable trong Python.",
            domain="python",
            concept_id="py-typing-mypy",
        ),
    ),
    (
        (
            "mypy",
            "type checking",
            "typing",
            "type hints",
            "static typing",
            "strict mode",
        ),
        LearningResource(
            title="mypy Official Documentation: Static Type Checker for Python",
            url="https://mypy.readthedocs.io/en/stable/",
            type="DOCS",
            description="Hướng dẫn kiểm tra kiểu tĩnh với mypy, strict mode, stub files và generic types.",
            domain="python",
            concept_id="py-typing-mypy",
        ),
    ),
    (
        (
            "pep 484",
            "typing",
            "type hints",
            "mypy",
            "type annotations",
        ),
        LearningResource(
            title="PEP 484 — Type Hints Specification",
            url="https://peps.python.org/pep-0484/",
            type="DOCS",
            description="Đặc tả chuẩn nền tảng về hệ thống Type Hints trong ngôn ngữ Python.",
            domain="python",
            concept_id="py-typing-mypy",
        ),
    ),
    (
        (
            "asyncio",
            "python asyncio",
            "async/await",
            "coroutine",
            "coroutines",
            "event loop",
            "taskgroup",
        ),
        LearningResource(
            title="Python Official Documentation: asyncio — Asynchronous I/O",
            url="https://docs.python.org/3/library/asyncio.html",
            type="DOCS",
            description="Tài liệu chính thức về coroutines, Tasks, TaskGroup, Event Loop và đồng bộ hóa asyncio.",
            domain="python",
            concept_id="py-asyncio-concurrency",
        ),
    ),
    (
        (
            "asyncio",
            "concurrency",
            "threading",
            "multiprocessing",
            "concurrent.futures",
            "gil",
        ),
        LearningResource(
            title="Python Standard Library: Concurrent Execution",
            url="https://docs.python.org/3/library/concurrency.html",
            type="DOCS",
            description="Tổng quan chính thức về threading, multiprocessing, concurrent.futures và mô hình đồng thời Python.",
            domain="python",
            concept_id="py-asyncio-concurrency",
        ),
    ),
    (
        (
            "asyncio",
            "async io",
            "python async",
            "coroutine",
            "concurrency",
        ),
        LearningResource(
            title="Real Python: Async IO in Python — A Complete Walkthrough",
            url="https://realpython.com/async-io-python/",
            type="TUTORIAL",
            description="Hướng dẫn chi tiết thực hành async/await, asyncio.gather, queue và kiểm soát đồng thời.",
            domain="python",
            concept_id="py-asyncio-concurrency",
        ),
    ),
    (
        (
            "pytest",
            "unit testing",
            "python testing",
            "fixtures",
            "parametrize",
            "monkeypatch",
            "tdd",
        ),
        LearningResource(
            title="pytest Official Documentation",
            url="https://docs.pytest.org/en/stable/",
            type="DOCS",
            description="Tài liệu chính thức pytest về fixtures, parametrize, markers, mocking và cấu trúc test suite.",
            domain="python",
            concept_id="py-testing-pytest",
        ),
    ),
    (
        (
            "unittest",
            "pytest",
            "python testing",
            "mock",
            "unittest.mock",
            "test coverage",
        ),
        LearningResource(
            title="Python Standard Library: unittest & unittest.mock",
            url="https://docs.python.org/3/library/unittest.html",
            type="DOCS",
            description="Tài liệu chuẩn thư viện kiểm thử đơn vị và kỹ thuật giả lập phụ thuộc trong Python.",
            domain="python",
            concept_id="py-testing-pytest",
        ),
    ),
    (
        (
            "pytest",
            "python testing",
            "fixtures",
            "tdd",
            "effective testing",
        ),
        LearningResource(
            title="Real Python: Effective Python Testing With pytest",
            url="https://realpython.com/pytest-python-testing/",
            type="TUTORIAL",
            description="Bài hướng dẫn thực chiến về fixtures, parametrized tests và tổ chức test tự động với pytest.",
            domain="python",
            concept_id="py-testing-pytest",
        ),
    ),
    (
        (
            "packaging",
            "pyproject.toml",
            "python packaging",
            "wheel",
            "sdist",
            "pypi",
            "virtualenv",
            "venv",
        ),
        LearningResource(
            title="Python Packaging User Guide (PyPA Official)",
            url="https://packaging.python.org/en/latest/",
            type="DOCS",
            description="Cẩm nang chính thức của PyPA về pyproject.toml, virtual environments, build wheel và phân phối gói.",
            domain="python",
            concept_id="py-packaging-uv-pip",
        ),
    ),
    (
        (
            "uv",
            "astral uv",
            "pyproject.toml",
            "python packaging",
            "lockfile",
            "dependency management",
        ),
        LearningResource(
            title="uv Official Documentation (Astral)",
            url="https://docs.astral.sh/uv/",
            type="DOCS",
            description="Tài liệu chính thức công cụ quản lý gói, môi trường ảo và dự án Python siêu nhanh uv.",
            domain="python",
            concept_id="py-packaging-uv-pip",
        ),
    ),
    (
        (
            "pip",
            "requirements.txt",
            "python packaging",
            "pyproject.toml",
            "packaging",
        ),
        LearningResource(
            title="pip Official Documentation",
            url="https://pip.pypa.io/en/stable/",
            type="DOCS",
            description="Tài liệu chính thức cài đặt, khóa phiên bản và quản lý thư viện Python bằng pip.",
            domain="python",
            concept_id="py-packaging-uv-pip",
        ),
    ),
    (
        (
            "fastapi",
            "starlette",
            "uvicorn",
            "dependency injection",
            "openapi python",
            "rest api python",
        ),
        LearningResource(
            title="FastAPI Official Tutorial & User Guide",
            url="https://fastapi.tiangolo.com/tutorial/",
            type="DOCS",
            description="Hướng dẫn chính thức FastAPI về routing, Depends, bảo mật OAuth2/JWT và tài liệu OpenAPI.",
            domain="python",
            concept_id="fastapi-routing-pydantic",
        ),
    ),
    (
        (
            "pydantic",
            "pydantic v2",
            "fastapi",
            "validation",
            "basemodel",
            "json schema",
        ),
        LearningResource(
            title="Pydantic v2 Official Documentation",
            url="https://docs.pydantic.dev/latest/",
            type="DOCS",
            description="Tài liệu chính thức Pydantic v2 về BaseModel, validators, serialization và settings.",
            domain="python",
            concept_id="fastapi-routing-pydantic",
        ),
    ),
    (
        (
            "fastapi",
            "fastapi async",
            "background tasks",
            "websockets fastapi",
            "sse fastapi",
        ),
        LearningResource(
            title="FastAPI Official Guide: Concurrency and async / await",
            url="https://fastapi.tiangolo.com/async/",
            type="DOCS",
            description="Giải thích chuẩn về cơ chế async/await, threadpool và hiệu năng I/O trong FastAPI.",
            domain="python",
            concept_id="fastapi-routing-pydantic",
        ),
    ),
    (
        (
            "httpx",
            "http client python",
            "async http",
            "scraping",
            "web scraping",
        ),
        LearningResource(
            title="HTTPX Official Documentation",
            url="https://www.python-httpx.org/",
            type="DOCS",
            description="Tài liệu chính thức HTTPX cho HTTP client đồng bộ/bất đồng bộ, timeout và HTTP/2 trong Python.",
            domain="python",
            concept_id="py-http-scraping",
        ),
    ),
    (
        (
            "requests",
            "python requests",
            "http client python",
            "scraping",
            "web scraping",
        ),
        LearningResource(
            title="Requests Official Documentation",
            url="https://requests.readthedocs.io/en/latest/",
            type="DOCS",
            description="Tài liệu chính thức thư viện Requests về gọi HTTP API, sessions, headers và xử lý lỗi.",
            domain="python",
            concept_id="py-http-scraping",
        ),
    ),
    (
        (
            "beautifulsoup",
            "bs4",
            "scraping",
            "web scraping",
            "html parser",
        ),
        LearningResource(
            title="Beautiful Soup 4 Official Documentation",
            url="https://beautiful-soup-4.readthedocs.io/en/latest/",
            type="DOCS",
            description="Tài liệu chính thức phân tích cú pháp HTML/XML và trích xuất dữ liệu web với Beautiful Soup.",
            domain="python",
            concept_id="py-http-scraping",
        ),
    ),
    (
        ("django", "drf", "django rest", "django orm"),
        LearningResource(
            title="Django Official Documentation",
            url="https://docs.djangoproject.com/en/stable/",
            type="DOCS",
            description="Tài liệu chính thức Django ORM, Views, Authentication và Security.",
            domain="backend",
            concept_id="fastapi-routing-pydantic",
        ),
    ),
    (
        ("drf", "django rest", "django rest framework", "serializer", "viewset"),
        LearningResource(
            title="Django REST Framework Official Documentation",
            url="https://www.django-rest-framework.org/",
            type="DOCS",
            description="Tài liệu chính thức xây dựng Web API với Serializers, ViewSets, Permissions và Authentication.",
            domain="backend",
            concept_id="fastapi-routing-pydantic",
        ),
    ),
    # --- Web / Frontend / Backend ---
    (
        (
            "typescript",
            "ts",
            "type system",
            "generics typescript",
            "utility types",
            "tsconfig",
        ),
        LearningResource(
            title="TypeScript Official Handbook",
            url="https://www.typescriptlang.org/docs/handbook/intro.html",
            type="DOCS",
            description="Cẩm nang chính thức TypeScript về Narrowing, Generics, Interfaces và kiểm tra kiểu tĩnh.",
            domain="frontend",
            concept_id="ts-type-system",
        ),
    ),
    (
        (
            "typescript",
            "mapped types",
            "conditional types",
            "utility types",
            "type inference",
        ),
        LearningResource(
            title="TypeScript Handbook: Creating Types from Types",
            url="https://www.typescriptlang.org/docs/handbook/2/types-from-types.html",
            type="DOCS",
            description="Tài liệu chuyên sâu về Generics, Keyof, Indexed Access, Conditional và Mapped Types.",
            domain="frontend",
            concept_id="ts-type-system",
        ),
    ),
    (
        (
            "angular",
            "angular signals",
            "standalone components",
            "rxjs",
            "zoneless",
            "primeng",
        ),
        LearningResource(
            title="Angular Official Documentation: Overview & Architecture",
            url="https://angular.dev/overview",
            type="DOCS",
            description="Tài liệu chính thức Angular hiện đại về Standalone Components, Control Flow, DI và Routing.",
            domain="frontend",
            concept_id="fe-angular-signals",
        ),
    ),
    (
        (
            "angular",
            "angular signals",
            "computed",
            "effect",
            "zoneless",
            "onpush",
        ),
        LearningResource(
            title="Angular Official Guide: Reactivity with Signals",
            url="https://angular.dev/guide/signals",
            type="DOCS",
            description="Hướng dẫn chính thức quản lý trạng thái reactive bằng signal(), computed(), effect() và linkedSignal().",
            domain="frontend",
            concept_id="fe-angular-signals",
        ),
    ),
    (
        ("primeng", "angular ui", "angular components"),
        LearningResource(
            title="PrimeNG Official Documentation",
            url="https://primeng.org/installation",
            type="DOCS",
            description="Tài liệu chính thức tích hợp, theming và sử dụng thư viện UI component PrimeNG cho Angular.",
            domain="frontend",
            concept_id="fe-angular-signals",
        ),
    ),
    (
        ("tailwind", "tailwindcss", "tailwind css", "responsive css", "css utility"),
        LearningResource(
            title="Tailwind CSS Official Documentation",
            url="https://tailwindcss.com/docs/styling-with-utility-classes",
            type="DOCS",
            description="Tài liệu chính thức Tailwind CSS về utility-first styling, responsive design, dark mode và tokens.",
            domain="frontend",
            concept_id="fe-css-tailwind",
        ),
    ),
    (
        (
            "javascript",
            "es6",
            "dom",
            "fetch api",
            "promise",
            "closures",
            "html",
            "css",
            "web api",
        ),
        LearningResource(
            title="MDN Web Docs: JavaScript Guide",
            url="https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide",
            type="DOCS",
            description="Tài liệu tham chiếu chuẩn ngành về JavaScript, Closures, Promises, Async/Await và DOM API.",
            domain="frontend",
            concept_id="js-es6-async-dom",
        ),
    ),
    (
        (
            "http",
            "rest",
            "rest api",
            "status codes",
            "cors",
            "cookies",
            "headers",
            "web security",
        ),
        LearningResource(
            title="MDN Web Docs: HTTP Overview & Reference",
            url="https://developer.mozilla.org/en-US/docs/Web/HTTP",
            type="DOCS",
            description="Tài liệu chuẩn về giao thức HTTP, phương thức REST, mã trạng thái, CORS, Caching và Cookies.",
            domain="backend",
            concept_id="http-rest-fundamentals",
        ),
    ),
    (
        ("openapi", "swagger", "api contract", "rest api", "api specification"),
        LearningResource(
            title="OpenAPI Specification Official Reference",
            url="https://swagger.io/specification/",
            type="DOCS",
            description="Đặc tả chuẩn OpenAPI cho thiết kế, mô tả hợp đồng REST API và sinh kiểu tự động.",
            domain="backend",
            concept_id="http-rest-fundamentals",
        ),
    ),
    # React & Next.js
    (
        ("react", "reactjs", "jsx", "react hooks", "useeffect", "usestate", "server components"),
        LearningResource(
            title="React Official Learn Documentation",
            url="https://react.dev/learn",
            type="DOCS",
            description="Tài liệu React hiện đại chính thức về Components, Hooks, State và Rendering.",
            domain="frontend",
            concept_id="fe-react-nextjs-app-router",
        ),
    ),
    (
        ("react", "react hooks", "useeffect", "usememo", "usecallback", "useref"),
        LearningResource(
            title="React Official Reference: Built-in Hooks",
            url="https://react.dev/reference/react/hooks",
            type="DOCS",
            description="Tài liệu tra cứu chuẩn toàn bộ Hooks của React và quy tắc sử dụng an toàn.",
            domain="frontend",
            concept_id="fe-react-nextjs-app-router",
        ),
    ),
    (
        ("nextjs", "next.js", "app router", "rsc", "ssr", "react"),
        LearningResource(
            title="Next.js Official App Router Documentation",
            url="https://nextjs.org/docs",
            type="DOCS",
            description="Tài liệu chính thức Next.js về App Router, Server Actions, Routing và Caching.",
            domain="frontend",
            concept_id="fe-react-nextjs-app-router",
        ),
    ),
    (
        ("nodejs", "node.js", "event loop", "npm", "backend javascript"),
        LearningResource(
            title="Node.js Official Learn Guide",
            url="https://nodejs.org/en/learn/getting-started/introduction-to-nodejs",
            type="DOCS",
            description="Tài liệu chính thức Node.js runtime, event loop và xử lý I/O bất đồng bộ.",
            domain="backend",
            concept_id="js-es6-async-dom",
        ),
    ),
    (
        ("express", "expressjs", "express.js", "nodejs", "middleware"),
        LearningResource(
            title="Express.js Official Routing & Middleware Guide",
            url="https://expressjs.com/en/guide/routing.html",
            type="DOCS",
            description="Tài liệu chính thức xây dựng REST API, routing và middleware với Express.js.",
            domain="backend",
            concept_id="http-rest-fundamentals",
        ),
    ),
    (
        ("nestjs", "nest.js", "dependency injection typescript", "nodejs"),
        LearningResource(
            title="NestJS Official Documentation",
            url="https://docs.nestjs.com/",
            type="DOCS",
            description="Tài liệu chính thức NestJS về Modules, Controllers, Providers, Guards và Interceptors.",
            domain="backend",
            concept_id="http-rest-fundamentals",
        ),
    ),
    (
        ("graphql", "apollo", "graphql schema", "mutation"),
        LearningResource(
            title="GraphQL Official Learn Guide",
            url="https://graphql.org/learn/",
            type="DOCS",
            description="Tài liệu chính thức về Query, Mutation, Schema và Type System trong GraphQL.",
            domain="backend",
            concept_id="http-rest-fundamentals",
        ),
    ),
    (
        ("grpc", "protobuf", "protocol buffers"),
        LearningResource(
            title="gRPC Official Documentation",
            url="https://grpc.io/docs/",
            type="DOCS",
            description="Tài liệu chính thức thiết kế dịch vụ RPC hiệu năng cao với Protocol Buffers và HTTP/2.",
            domain="backend",
            concept_id="http-rest-fundamentals",
        ),
    ),
    (
        ("vue", "vuejs", "vue.js", "nuxt"),
        LearningResource(
            title="Vue.js Official Guide",
            url="https://vuejs.org/guide/introduction.html",
            type="DOCS",
            description="Tài liệu chính thức Vue 3 Composition API, Reactivity và Components.",
            domain="frontend",
            concept_id="js-es6-async-dom",
        ),
    ),
    # --- Databases & Infra ---
    (
        (
            "postgresql",
            "postgres",
            "sql",
            "acid",
            "transaction",
            "mvcc",
            "relational database",
            "pgvector",
        ),
        LearningResource(
            title="PostgreSQL Official Documentation",
            url="https://www.postgresql.org/docs/current/",
            type="DOCS",
            description="Tài liệu chính thức PostgreSQL về truy vấn SQL, Transactions, MVCC, JSONB và tối ưu hiệu năng.",
            domain="databases",
            concept_id="db-postgresql-indexing",
        ),
    ),
    (
        (
            "postgresql",
            "postgres",
            "sql index",
            "indexing",
            "btree",
            "explain analyze",
            "query optimization",
        ),
        LearningResource(
            title="PostgreSQL Documentation: Indexes & Query Planning",
            url="https://www.postgresql.org/docs/current/indexes.html",
            type="DOCS",
            description="Tài liệu chính thức về B-Tree, GIN, GiST, Partial Index và tối ưu hóa câu lệnh SQL.",
            domain="databases",
            concept_id="db-postgresql-indexing",
        ),
    ),
    (
        ("postgresql", "sql", "joins", "cte", "window functions", "postgresqltutorial"),
        LearningResource(
            title="PostgreSQL Tutorial: Practical SQL & Querying",
            url="https://www.postgresqltutorial.com/",
            type="TUTORIAL",
            description="Hướng dẫn thực hành SQL từ cơ bản đến nâng cao: JOIN, CTE, Window Functions và Indexing.",
            domain="databases",
            concept_id="db-postgresql-indexing",
        ),
    ),
    (
        ("sqlalchemy", "orm", "asyncpg", "unit of work", "database python"),
        LearningResource(
            title="SQLAlchemy 2.0 Official Documentation",
            url="https://docs.sqlalchemy.org/en/20/",
            type="DOCS",
            description="Tài liệu chính thức SQLAlchemy 2.0 về ORM Mapped, AsyncSession, Core queries và Transactions.",
            domain="databases",
            concept_id="db-sqlalchemy-alembic",
        ),
    ),
    (
        ("alembic", "database migration", "schema migration", "sqlalchemy"),
        LearningResource(
            title="Alembic Official Documentation",
            url="https://alembic.sqlalchemy.org/en/latest/",
            type="DOCS",
            description="Tài liệu chính thức quản lý phiên bản schema và viết migration upgrade/downgrade với Alembic.",
            domain="databases",
            concept_id="db-sqlalchemy-alembic",
        ),
    ),
    (
        ("redis", "caching", "cache", "redis streams", "pub/sub"),
        LearningResource(
            title="Redis Official Documentation",
            url="https://redis.io/docs/latest/",
            type="DOCS",
            description="Tài liệu chính thức Redis về cấu trúc dữ liệu, Caching, Streams và Persistence.",
            domain="system-design",
            concept_id="sys-caching-redis-queues",
        ),
    ),
    # Docker & Containers
    (
        ("docker", "dockerfile", "docker compose", "container", "containers", "oci"),
        LearningResource(
            title="Docker Official Get Started Guide",
            url="https://docs.docker.com/get-started/",
            type="DOCS",
            description="Hướng dẫn chính thức về containerization, Dockerfile multi-stage build, networking và volumes.",
            domain="devops",
            concept_id="docker-containers-compose",
        ),
    ),
    (
        ("docker compose", "docker", "multi-container"),
        LearningResource(
            title="Docker Compose Official Documentation",
            url="https://docs.docker.com/compose/",
            type="DOCS",
            description="Tài liệu chính thức điều phối nhiều container bằng compose.yaml.",
            domain="devops",
            concept_id="docker-containers-compose",
        ),
    ),
    # Kubernetes & Cloud Native
    (
        ("kubernetes", "k8s", "kubectl", "pod", "deployment", "helm", "ingress", "cni", "kube"),
        LearningResource(
            title="Kubernetes Official Documentation: Concepts & Workloads",
            url="https://kubernetes.io/docs/concepts/overview/",
            type="DOCS",
            description="Tài liệu chính thức về kiến trúc cluster, Pods, Deployments, Services và Networking.",
            domain="kubernetes",
            concept_id="k8s-architecture-workloads",
        ),
    ),
    (
        ("kubernetes", "k8s", "kubectl", "helm", "eks", "container orchestration"),
        LearningResource(
            title="Kubernetes Basics Interactive Tutorials",
            url="https://kubernetes.io/docs/tutorials/kubernetes-basics/",
            type="TUTORIAL",
            description="Hướng dẫn thực hành triển khai, scale và cập nhật ứng dụng trên Kubernetes.",
            domain="kubernetes",
            concept_id="k8s-architecture-workloads",
        ),
    ),
    # Git / GitHub / CI-CD / Linux / Shell
    (
        ("git", "version control", "branching", "rebase", "merge", "git workflow"),
        LearningResource(
            title="Git Official Reference Manual",
            url="https://git-scm.com/doc",
            type="DOCS",
            description="Tài liệu chính thức Git branching, rebasing, merging và quy trình làm việc.",
            domain="devops",
            concept_id="devops-git-cicd",
        ),
    ),
    (
        ("github", "pull request", "git", "code review", "git workflow"),
        LearningResource(
            title="GitHub Official Get Started Documentation",
            url="https://docs.github.com/en/get-started",
            type="DOCS",
            description="Hướng dẫn chính thức quản lý repository, Pull Requests, branch protection và cộng tác trên GitHub.",
            domain="devops",
            concept_id="devops-git-cicd",
        ),
    ),
    (
        ("ci/cd", "cicd", "github actions", "pipeline", "continuous integration", "devops"),
        LearningResource(
            title="GitHub Actions Official Documentation",
            url="https://docs.github.com/en/actions",
            type="DOCS",
            description="Tài liệu chính thức xây dựng pipeline CI/CD tự động hóa test, lint, build và deploy.",
            domain="devops",
            concept_id="devops-git-cicd",
        ),
    ),
    (
        ("ci/cd", "gitlab ci", "pipeline", "continuous delivery"),
        LearningResource(
            title="GitLab CI/CD Official Documentation",
            url="https://docs.gitlab.com/ee/ci/",
            type="DOCS",
            description="Tài liệu chính thức thiết kế pipeline kiểm thử và triển khai liên tục với GitLab CI/CD.",
            domain="devops",
            concept_id="devops-git-cicd",
        ),
    ),
    (
        ("linux", "bash", "shell", "shell scripting", "cli", "terminal", "posix"),
        LearningResource(
            title="GNU Bash Reference Manual",
            url="https://www.gnu.org/software/bash/manual/bash.html",
            type="DOCS",
            description="Tài liệu chuẩn về Bash shell, pipes, redirection, scripting và quản trị tiến trình Linux.",
            domain="devops",
            concept_id="linux-shell-fundamentals",
        ),
    ),
    # eBPF & Linux Kernel Observability
    (
        ("ebpf", "bpf", "xdp", "cilium", "libbpf", "kprobe", "tracepoint", "kernel observability"),
        LearningResource(
            title="eBPF.io: What is eBPF? Architecture & Use Cases",
            url="https://ebpf.io/what-is-ebpf/",
            type="DOCS",
            description="Tài liệu chính thức về kiến trúc eBPF, verifier, maps, hooks và ứng dụng observability/networking.",
            domain="ebpf",
            concept_id="ebpf-kernel-observability",
        ),
    ),
    (
        ("ebpf", "bpf", "xdp", "libbpf", "linux kernel", "bpf_prog"),
        LearningResource(
            title="Linux Kernel BPF Documentation",
            url="https://docs.kernel.org/bpf/index.html",
            type="DOCS",
            description="Đặc tả chính thức từ Linux Kernel về BPF instruction set, verifier và helpers.",
            domain="ebpf",
            concept_id="ebpf-kernel-observability",
        ),
    ),
    # Go (Golang)
    (
        ("golang", "go", "goroutine", "goroutines", "channels", "go modules", "gin", "grpc go"),
        LearningResource(
            title="Effective Go — Official Go Documentation",
            url="https://go.dev/doc/effective_go",
            type="DOCS",
            description="Cẩm nang chính thức viết mã Go idiomatic: goroutines, channels, interfaces và error handling.",
            domain="go",
            concept_id="go-fundamentals-concurrency",
        ),
    ),
    (
        ("golang", "go", "tour of go", "goroutine"),
        LearningResource(
            title="A Tour of Go — Official Interactive Guide",
            url="https://go.dev/tour/welcome/1",
            type="TUTORIAL",
            description="Bài học tương tác chính thức từ go.dev về cú pháp, concurrency và generics trong Go.",
            domain="go",
            concept_id="go-fundamentals-concurrency",
        ),
    ),
    (
        ("golang", "go web", "gin", "go rest api"),
        LearningResource(
            title="Go Official Tutorial: Developing a RESTful API with Go and Gin",
            url="https://go.dev/doc/tutorial/web-service-gin",
            type="TUTORIAL",
            description="Hướng dẫn chính thức xây dựng dịch vụ REST API với Go và framework Gin.",
            domain="go",
            concept_id="go-fundamentals-concurrency",
        ),
    ),
    # Rust
    (
        ("rust", "rustlang", "cargo", "ownership", "borrow checker", "lifetimes", "tokio"),
        LearningResource(
            title="The Rust Programming Language (Official Book)",
            url="https://doc.rust-lang.org/book/",
            type="BOOK",
            description="Giáo trình chính thức về Ownership, Borrowing, Lifetimes, Traits và Async Rust.",
            domain="rust",
            concept_id="rust-ownership-async",
        ),
    ),
    (
        ("rust", "rustlang", "std", "cargo", "tokio", "trait"),
        LearningResource(
            title="Rust Standard Library Official Reference",
            url="https://doc.rust-lang.org/std/",
            type="DOCS",
            description="Tài liệu tra cứu chính thức các module chuẩn, collections, sync và concurrency của Rust.",
            domain="rust",
            concept_id="rust-ownership-async",
        ),
    ),
    (
        ("tokio", "async rust", "rust concurrency", "futures rust"),
        LearningResource(
            title="Tokio Official Tutorial: Asynchronous Rust Runtime",
            url="https://tokio.rs/tokio/tutorial",
            type="TUTORIAL",
            description="Hướng dẫn chính thức viết ứng dụng mạng và bất đồng bộ hiệu năng cao với Tokio trong Rust.",
            domain="rust",
            concept_id="rust-ownership-async",
        ),
    ),
    # Java & Spring Boot
    (
        ("java", "jvm", "jdk", "maven", "gradle", "spring", "spring boot"),
        LearningResource(
            title="Oracle Official Java Documentation",
            url="https://docs.oracle.com/en/java/",
            type="DOCS",
            description="Tài liệu ngôn ngữ Java, JVM, Collections, Concurrency và chuẩn Java SE.",
            domain="java",
            concept_id="java-spring-boot-apis",
        ),
    ),
    (
        ("spring", "spring boot", "spring security", "jpa", "hibernate", "java"),
        LearningResource(
            title="Spring Boot Official Reference Documentation",
            url="https://docs.spring.io/spring-boot/index.html",
            type="DOCS",
            description="Hướng dẫn chính thức xây dựng REST API, JPA/Hibernate và Spring Security với Spring Boot.",
            domain="java",
            concept_id="java-spring-boot-apis",
        ),
    ),
    (
        ("spring", "spring boot", "spring guides", "spring data"),
        LearningResource(
            title="Spring Official Hands-On Guides",
            url="https://spring.io/guides",
            type="TUTORIAL",
            description="Bộ bài thực hành chính thức từ Spring về REST, JPA, Security và Messaging.",
            domain="java",
            concept_id="java-spring-boot-apis",
        ),
    ),
    # --- CS / Algorithms / System Design / Security ---
    (
        (
            "algorithms",
            "data structures",
            "dsa",
            "dynamic programming",
            "graph",
            "trees",
            "binary search",
            "thuật toán",
            "cấu trúc dữ liệu",
        ),
        LearningResource(
            title="CP-Algorithms: Data Structures & Algorithms Reference",
            url="https://cp-algorithms.com/",
            type="DOCS",
            description="Tài liệu thuật toán và cấu trúc dữ liệu chuyên sâu: đồ thị, quy hoạch động, cây và độ phức tạp.",
            domain="computer-science",
            concept_id="dsa-complexity-arrays-hashing",
        ),
    ),
    (
        (
            "dsa",
            "leetcode",
            "neetcode",
            "coding interview",
            "two pointers",
            "sliding window",
            "algorithms",
        ),
        LearningResource(
            title="NeetCode Practice Roadmap",
            url="https://neetcode.io/practice",
            type="PRACTICE",
            description="Lộ trình bài tập cấu trúc dữ liệu và thuật toán phân nhóm theo mẫu tư duy chuẩn phỏng vấn.",
            domain="computer-science",
            concept_id="dsa-complexity-arrays-hashing",
        ),
    ),
    (
        ("leetcode", "coding interview", "dsa", "algorithms", "data structures"),
        LearningResource(
            title="LeetCode Explore Cards: Data Structures & Algorithms",
            url="https://leetcode.com/explore/",
            type="PRACTICE",
            description="Chuỗi bài học lý thuyết kết hợp thực hành lập trình thuật toán theo chủ đề trên LeetCode.",
            domain="computer-science",
            concept_id="dsa-complexity-arrays-hashing",
        ),
    ),
    (
        (
            "kafka",
            "apache kafka",
            "event streaming",
            "consumer group",
            "kafka streams",
            "broker",
            "partition",
        ),
        LearningResource(
            title="Apache Kafka Official Documentation",
            url="https://kafka.apache.org/documentation/",
            type="DOCS",
            description="Tài liệu chính thức về kiến trúc Broker, Topic/Partition, Producer/Consumer và Kafka Streams.",
            domain="distributed-systems",
            concept_id="dist-kafka-event-streaming",
        ),
    ),
    (
        (
            "distributed systems",
            "distributed",
            "consensus",
            "raft",
            "paxos",
            "saga",
            "event sourcing",
            "cqrs",
            "replication",
            "two-phase commit",
        ),
        LearningResource(
            title="Patterns of Distributed Systems — Martin Fowler",
            url="https://martinfowler.com/articles/patterns-of-distributed-systems/",
            type="DOCS",
            description="Tổng hợp các mẫu thiết kế hệ thống phân tán cốt lõi: Consensus, WAL, Idempotent Receiver, Lease.",
            domain="distributed-systems",
            concept_id="dist-kafka-event-streaming",
        ),
    ),
    (
        (
            "system design",
            "hexagonal",
            "modular monolith",
            "ddd",
            "architecture",
            "clean architecture",
        ),
        LearningResource(
            title="Cloud & Enterprise Architecture Design Patterns — Microsoft Learn",
            url="https://learn.microsoft.com/en-us/azure/architecture/patterns/",
            type="DOCS",
            description="Danh mục mẫu kiến trúc hệ thống chuẩn công nghiệp: Circuit Breaker, CQRS, Outbox, Saga.",
            domain="system-design",
            concept_id="sys-hexagonal-modular-monolith",
        ),
    ),
    (
        ("outbox", "transactional outbox", "sse", "server-sent events", "event-driven"),
        LearningResource(
            title="Transactional Outbox Pattern — Microservices.io",
            url="https://microservices.io/patterns/data/transactional-outbox.html",
            type="DOCS",
            description="Đặc tả chuẩn mẫu Transactional Outbox đảm bảo nhất quán dữ liệu và sự kiện.",
            domain="system-design",
            concept_id="sys-transactional-outbox-sse",
        ),
    ),
    (
        (
            "security",
            "owasp",
            "owasp top 10",
            "xss",
            "sql injection",
            "csrf",
            "ssrf",
            "idor",
            "appsec",
            "bảo mật",
        ),
        LearningResource(
            title="OWASP Top Ten Web Application Security Risks",
            url="https://owasp.org/www-project-top-ten/",
            type="DOCS",
            description="Chuẩn OWASP Top 10 về nhận diện và phòng chống lỗ hổng bảo mật ứng dụng web phổ biến nhất.",
            domain="security",
            concept_id="sec-owasp-web-security",
        ),
    ),
    (
        (
            "security",
            "owasp",
            "authentication",
            "jwt",
            "authorization",
            "ssrf",
            "csrf",
            "xss",
            "password hashing",
        ),
        LearningResource(
            title="OWASP Cheat Sheet Series",
            url="https://cheatsheetseries.owasp.org/",
            type="DOCS",
            description="Bộ hướng dẫn kỹ thuật thực thi bảo mật chuẩn OWASP cho xác thực, phiên làm việc, SSRF và API.",
            domain="security",
            concept_id="sec-owasp-web-security",
        ),
    ),
    # AWS & Cloud Architecture
    (
        ("aws", "amazon web services", "iam", "vpc", "ec2", "s3", "lambda", "ecs", "eks", "cloud"),
        LearningResource(
            title="AWS Official Documentation",
            url="https://docs.aws.amazon.com/",
            type="DOCS",
            description="Tài liệu chính thức cho các dịch vụ AWS cốt lõi: IAM, VPC, EC2, S3, RDS, ECS và Lambda.",
            domain="cloud",
            concept_id="cloud-aws-core-iam-vpc",
        ),
    ),
    (
        ("aws", "well-architected", "cloud architecture", "cloud"),
        LearningResource(
            title="AWS Well-Architected Framework",
            url="https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html",
            type="DOCS",
            description="Chuẩn thiết kế kiến trúc đám mây an toàn, bền vững, hiệu năng cao và tối ưu chi phí.",
            domain="cloud",
            concept_id="cloud-aws-core-iam-vpc",
        ),
    ),
    (
        ("terraform", "iac", "infrastructure as code", "hcl"),
        LearningResource(
            title="Terraform Official Documentation — HashiCorp Developer",
            url="https://developer.hashicorp.com/terraform/docs",
            type="DOCS",
            description="Tài liệu chính thức quản trị hạ tầng bằng mã nguồn với Terraform.",
            domain="devops",
            concept_id="cloud-aws-core-iam-vpc",
        ),
    ),
    (
        ("prometheus", "grafana", "observability", "metrics", "monitoring"),
        LearningResource(
            title="Prometheus Official Overview & Documentation",
            url="https://prometheus.io/docs/introduction/overview/",
            type="DOCS",
            description="Tài liệu chính thức thu thập metrics, PromQL và cảnh báo giám sát hệ thống.",
            domain="devops",
            concept_id="k8s-architecture-workloads",
        ),
    ),
    # --- Machine Learning, Data Science & AI/LLM Engineering ---
    (
        ("numpy", "ndarray", "vectorization", "linear algebra python", "scientific computing"),
        LearningResource(
            title="NumPy Official Documentation",
            url="https://numpy.org/doc/stable/",
            type="DOCS",
            description="Tài liệu chính thức NumPy về mảng đa chiều ndarray, broadcasting và đại số tuyến tính.",
            domain="machine-learning",
            concept_id="ml-math-numpy-pandas",
        ),
    ),
    (
        ("pandas", "dataframe", "data analysis", "data preprocessing", "etl python"),
        LearningResource(
            title="Pandas Official User Guide",
            url="https://pandas.pydata.org/docs/user_guide/index.html",
            type="DOCS",
            description="Tài liệu chính thức Pandas xử lý dữ liệu dạng bảng DataFrame, groupby, merge và time-series.",
            domain="machine-learning",
            concept_id="ml-math-numpy-pandas",
        ),
    ),
    (
        (
            "scikit-learn",
            "sklearn",
            "machine learning",
            "supervised learning",
            "regression",
            "classification",
        ),
        LearningResource(
            title="scikit-learn Official User Guide",
            url="https://scikit-learn.org/stable/user_guide.html",
            type="DOCS",
            description="Tài liệu chính thức về mô hình học có giám sát, Cross-Validation và đánh giá hiệu năng.",
            domain="machine-learning",
            concept_id="ml-supervised-evaluation",
        ),
    ),
    (
        (
            "machine learning",
            "ml fundamentals",
            "gradient descent",
            "overfitting",
            "feature engineering",
            "học máy",
        ),
        LearningResource(
            title="Google Machine Learning Crash Course",
            url="https://developers.google.com/machine-learning/crash-course",
            type="TUTORIAL",
            description="Khóa học nền tảng miễn phí của Google về hồi quy, phân loại, gradient descent và đánh giá mô hình.",
            domain="machine-learning",
            concept_id="ml-supervised-evaluation",
        ),
    ),
    (
        ("pytorch", "deep learning", "neural network", "transformer", "backpropagation"),
        LearningResource(
            title="PyTorch Official Documentation",
            url="https://pytorch.org/docs/stable/index.html",
            type="DOCS",
            description="Tài liệu chính thức PyTorch về Tensors, Autograd, nn.Module và huấn luyện mô hình sâu.",
            domain="machine-learning",
            concept_id="ml-deep-learning-pytorch",
        ),
    ),
    (
        ("pytorch", "deep learning", "neural network", "training loop", "cnn", "rnn"),
        LearningResource(
            title="PyTorch Official Tutorials",
            url="https://pytorch.org/tutorials/",
            type="TUTORIAL",
            description="Chuỗi bài hướng dẫn thực hành huấn luyện mạng nơ-ron, NLP và Computer Vision với PyTorch.",
            domain="machine-learning",
            concept_id="ml-deep-learning-pytorch",
        ),
    ),
    (
        ("llm", "gemini", "rag", "agent", "agents", "structured output", "function calling"),
        LearningResource(
            title="Google Gemini API Official Documentation",
            url="https://ai.google.dev/gemini-api/docs",
            type="DOCS",
            description="Tài liệu chính thức Gemini API về Structured Outputs, Function Calling và Grounding.",
            domain="machine-learning",
            concept_id="ai-llm-structured-rag-agents",
        ),
    ),
    (
        ("prompt engineering", "prompting", "few-shot", "chain of thought", "llm", "rag"),
        LearningResource(
            title="Gemini API Official Prompting Strategies",
            url="https://ai.google.dev/gemini-api/docs/prompting-strategies",
            type="DOCS",
            description="Hướng dẫn chính thức thiết kế prompt hiệu quả, few-shot, ràng buộc ngữ cảnh và giảm ảo giác.",
            domain="machine-learning",
            concept_id="ai-llm-structured-rag-agents",
        ),
    ),
    (
        ("prompt engineering", "llm", "structured outputs", "rag", "ai engineering"),
        LearningResource(
            title="OpenAI Official Prompt Engineering Guide",
            url="https://platform.openai.com/docs/guides/prompt-engineering",
            type="DOCS",
            description="Cẩm nang kỹ thuật thiết kế prompt, phân tách tác vụ, đánh giá hệ thống và kiểm soát đầu ra LLM.",
            domain="machine-learning",
            concept_id="ai-llm-structured-rag-agents",
        ),
    ),
    (
        ("huggingface", "transformers", "llm", "fine-tuning", "rag", "embeddings"),
        LearningResource(
            title="Hugging Face Official Documentation",
            url="https://huggingface.co/docs",
            type="DOCS",
            description="Tài liệu chính thức Transformers, Tokenizers, Datasets và mô hình ngôn ngữ lớn.",
            domain="machine-learning",
            concept_id="ai-llm-structured-rag-agents",
        ),
    ),
    # --- Mobile & Systems ---
    (
        ("flutter", "dart", "widget"),
        LearningResource(
            title="Flutter Official Documentation",
            url="https://docs.flutter.dev/",
            type="DOCS",
            description="Tài liệu chính thức xây dựng ứng dụng đa nền tảng với Flutter và Dart.",
            domain="mobile",
            concept_id="fe-react-nextjs-app-router",
        ),
    ),
    (
        ("c++", "cpp", "stl", "std::"),
        LearningResource(
            title="C++ Reference Official Documentation",
            url="https://en.cppreference.com/w/",
            type="DOCS",
            description="Tài liệu tra cứu chuẩn C++ hiện đại, STL containers, algorithms và concurrency.",
            domain="systems",
            concept_id="dsa-complexity-arrays-hashing",
        ),
    ),
    # --- English / IELTS / Academic Writing ---
    (
        (
            "ielts",
            "academic english",
            "ielts writing",
            "ielts speaking",
            "ielts reading",
            "ielts listening",
            "ielts band",
            "english",
        ),
        LearningResource(
            title="IELTS Official Preparation Resources",
            url="https://ielts.org/take-a-test/preparation-resources",
            type="DOCS",
            description="Tài liệu luyện thi IELTS chính thức gồm đề mẫu Listening, Reading, Writing và Speaking.",
            domain="english",
            concept_id="eng-ielts-academic-skills",
        ),
    ),
    (
        ("ielts", "academic english", "british council", "english grammar", "writing", "english"),
        LearningResource(
            title="British Council LearnEnglish Official Hub",
            url="https://learnenglish.britishcouncil.org/",
            type="PRACTICE",
            description="Kho bài học và thực hành Academic English, ngữ pháp, từ vựng và kỹ năng viết chuẩn CEFR/IELTS.",
            domain="english",
            concept_id="eng-ielts-academic-skills",
        ),
    ),
    (
        ("ielts", "cambridge english", "english", "vocabulary", "cefr", "english grammar"),
        LearningResource(
            title="Cambridge English Official Learning Activities",
            url="https://www.cambridgeenglish.org/learning-english/",
            type="PRACTICE",
            description="Bài tập luyện nghe, đọc, viết, ngữ pháp và từ vựng tiếng Anh học thuật chuẩn Cambridge.",
            domain="english",
            concept_id="eng-ielts-academic-skills",
        ),
    ),
    (
        ("academic writing", "essay", "ielts writing", "research writing", "writing"),
        LearningResource(
            title="Purdue OWL: Academic Writing & Grammar Guide",
            url="https://owl.purdue.edu/owl/general_writing/academic_writing/index.html",
            type="DOCS",
            description="Hướng dẫn chuẩn học thuật về cấu trúc bài luận, lập luận mạch lạc và trích dẫn.",
            domain="english",
            concept_id="eng-ielts-academic-skills",
        ),
    ),
    # --- Accounting & Finance (Kế toán – Tài chính: International + Vietnam Official) ---
    (
        (
            "kế toán",
            "phương trình kế toán",
            "định khoản",
            "bút toán",
            "hạch toán",
            "tài sản và nguồn vốn",
            "bảng cân đối kế toán",
            "sổ cái",
            "nhật ký chung",
            "accounting",
            "bookkeeping",
            "financial accounting",
            "managerial accounting",
            "balance sheet",
        ),
        LearningResource(
            title="AccountingCoach: Nguyên lý Kế toán, Phương trình Kế toán & Định khoản",
            url="https://www.accountingcoach.com/",
            type="TUTORIAL",
            description=(
                "Tài liệu thực hành chuẩn quốc tế về phương trình kế toán, định khoản Nợ/Có, "
                "bảng cân đối kế toán, sổ cái và các nghiệp vụ kế toán cơ bản."
            ),
            domain="accounting-finance",
            concept_id="acc-fundamentals",
        ),
    ),
    (
        (
            "kế toán quản trị",
            "kế toán tài chính",
            "báo cáo tài chính",
            "phân tích báo cáo tài chính",
            "phân tích tài chính",
            "bảng cân đối kế toán",
            "báo cáo kết quả kinh doanh",
            "lưu chuyển tiền tệ",
            "tài chính doanh nghiệp",
            "chi phí giá thành",
            "accounting",
            "corporate finance",
            "financial analysis",
            "financial statements",
            "managerial accounting",
            "income statement",
            "cash flow",
        ),
        LearningResource(
            title="Corporate Finance Institute (CFI): Kế toán Quản trị & Phân tích Báo cáo Tài chính",
            url="https://corporatefinanceinstitute.com/resources/accounting/",
            type="DOCS",
            description=(
                "Hệ thống bài học chuyên sâu về kế toán quản trị, đọc hiểu và phân tích "
                "3 báo cáo tài chính, chi phí, dòng tiền và tài chính doanh nghiệp."
            ),
            domain="accounting-finance",
            concept_id="acc-managerial-analysis",
        ),
    ),
    (
        (
            "chuẩn mực kế toán",
            "báo cáo tài chính",
            "ifrs",
            "ias",
            "vas",
            "gaap",
            "bảng cân đối kế toán",
            "lưu chuyển tiền tệ",
            "financial statements",
            "accounting",
            "kế toán",
        ),
        LearningResource(
            title="IFRS Foundation: Danh mục Chuẩn mực Báo cáo Tài chính Quốc tế (IFRS/IAS)",
            url="https://www.ifrs.org/issued-standards/list-of-standards/",
            type="DOCS",
            description=(
                "Nguồn tra cứu chính thức các chuẩn mực kế toán quốc tế IFRS/IAS về ghi nhận "
                "doanh thu, tài sản, nợ phải trả và trình bày báo cáo tài chính."
            ),
            domain="accounting-finance",
            concept_id="acc-financial-statements",
        ),
    ),
    (
        (
            "phân tích tài chính",
            "phân tích báo cáo tài chính",
            "tài chính doanh nghiệp",
            "báo cáo tài chính",
            "tài sản và nguồn vốn",
            "khấu hao",
            "financial analysis",
            "corporate finance",
            "balance sheet",
            "cash flow",
            "income statement",
            "accounting",
        ),
        LearningResource(
            title="Investopedia Financial Dictionary: Từ điển Tài chính & Chỉ số Phân tích",
            url="https://www.investopedia.com/financial-term-dictionary-4769738",
            type="DOCS",
            description=(
                "Từ điển và tài liệu tham chiếu chuẩn về các chỉ số tài chính (ROE, ROA, EBITDA, "
                "dòng tiền tự do), định giá và thuật ngữ kế toán doanh nghiệp."
            ),
            domain="accounting-finance",
            concept_id="acc-managerial-analysis",
        ),
    ),
    (
        (
            "kế toán",
            "chuẩn mực kế toán",
            "thông tư 200",
            "thông tư 133",
            "luật kế toán",
            "báo cáo tài chính",
            "kế toán quản trị",
            "kế toán thuế",
            "tài chính doanh nghiệp",
            "vas",
        ),
        LearningResource(
            title="Bộ Tài chính Việt Nam (MOF): Chính sách Tài chính & Chế độ Kế toán",
            url="https://mof.gov.vn/",
            type="DOCS",
            description=(
                "Cổng thông tin chính thức của Bộ Tài chính Việt Nam công bố chuẩn mực kế toán "
                "Việt Nam (VAS), chế độ kế toán doanh nghiệp và văn bản hướng dẫn."
            ),
            domain="accounting-finance",
            concept_id="acc-vn-standards-tax",
        ),
    ),
    (
        (
            "kế toán thuế",
            "thuế gtgt",
            "thuế tndn",
            "thuế tncn",
            "kế toán",
            "báo cáo tài chính",
            "thông tư 200",
            "thông tư 133",
        ),
        LearningResource(
            title="Tổng cục Thuế Việt Nam (GDT): Chính sách & Hướng dẫn Kê khai Thuế",
            url="https://www.gdt.gov.vn/",
            type="DOCS",
            description=(
                "Cổng thông tin chính thức của Tổng cục Thuế về luật thuế GTGT, TNDN, TNCN, "
                "hóa đơn điện tử và quyết toán thuế doanh nghiệp."
            ),
            domain="accounting-finance",
            concept_id="acc-vn-standards-tax",
        ),
    ),
    (
        (
            "thông tư 200",
            "thông tư 133",
            "luật kế toán",
            "chuẩn mực kế toán",
            "kế toán",
            "định khoản",
            "báo cáo tài chính",
            "kế toán thuế",
            "vas",
        ),
        LearningResource(
            title="Cổng Văn bản Pháp luật Quốc gia (VBPL): Luật Kế toán, Thông tư 200 & 133",
            url="https://vbpl.vn/",
            type="DOCS",
            description=(
                "Tra cứu chính thức văn bản hợp nhất Luật Kế toán, Thông tư 200/2014/TT-BTC và "
                "Thông tư 133/2016/TT-BTC về hệ thống tài khoản và lập báo cáo tài chính."
            ),
            domain="accounting-finance",
            concept_id="acc-vn-standards-tax",
        ),
    ),
    # --- Digital Marketing & Branding (Marketing: International + Vietnam Official) ---
    (
        (
            "marketing",
            "digital marketing",
            "tiếp thị",
            "tiếp thị số",
            "google ads",
            "sem",
            "performance marketing",
            "growth marketing",
        ),
        LearningResource(
            title="Google Skillshop: Khóa học Chính thức Google Ads, Analytics & Digital Marketing",
            url="https://skillshop.withgoogle.com/",
            type="TUTORIAL",
            description=(
                "Nền tảng đào tạo chính thức từ Google về Google Ads, Google Analytics 4, "
                "đo lường chuyển đổi và tối ưu chiến dịch tiếp thị số."
            ),
            domain="marketing",
            concept_id="mkt-digital-fundamentals",
        ),
    ),
    (
        (
            "marketing",
            "digital marketing",
            "inbound marketing",
            "content marketing",
            "email marketing",
            "social media marketing",
            "phễu marketing",
            "marketing funnel",
            "chân dung khách hàng",
            "tiếp thị",
        ),
        LearningResource(
            title="HubSpot Academy: Inbound Marketing, Content & Email Marketing",
            url="https://academy.hubspot.com/",
            type="TUTORIAL",
            description=(
                "Thư viện khóa học thực hành về Inbound Marketing, chiến lược nội dung, "
                "xây dựng phễu chuyển đổi và chăm sóc khách hàng qua email."
            ),
            domain="marketing",
            concept_id="mkt-seo-content",
        ),
    ),
    (
        (
            "seo",
            "sem",
            "content marketing",
            "digital marketing",
            "marketing",
            "tiếp thị số",
        ),
        LearningResource(
            title="Google Search Central: Hướng dẫn SEO Nền tảng Chính thức (SEO Starter Guide)",
            url="https://developers.google.com/search/docs/fundamentals/seo-starter-guide",
            type="DOCS",
            description=(
                "Tài liệu chính thức từ Google Search về tối ưu hóa công cụ tìm kiếm (SEO), "
                "cấu trúc trang web, nội dung hữu ích và lập chỉ mục."
            ),
            domain="marketing",
            concept_id="mkt-seo-content",
        ),
    ),
    (
        (
            "marketing",
            "digital marketing",
            "branding",
            "thương hiệu",
            "xây dựng thương hiệu",
            "khách hàng mục tiêu",
            "tiếp thị",
        ),
        LearningResource(
            title="Think with Google: Nghiên cứu Hành vi Người tiêu dùng & Chiến lược Thương hiệu",
            url="https://www.thinkwithgoogle.com/",
            type="DOCS",
            description=(
                "Nghiên cứu thị trường, hành trình khách hàng đa kênh và case study xây dựng "
                "thương hiệu chuẩn dữ liệu từ Google."
            ),
            domain="marketing",
            concept_id="mkt-branding-analytics",
        ),
    ),
    (
        (
            "marketing",
            "digital marketing",
            "tiếp thị",
            "tiếp thị số",
            "thương hiệu",
            "xây dựng thương hiệu",
            "khách hàng mục tiêu",
            "thương mại điện tử",
        ),
        LearningResource(
            title="Think with Google Việt Nam: Dữ liệu Thị trường & Xu hướng Digital Marketing",
            url="https://www.thinkwithgoogle.com/intl/vi-vn/",
            type="DOCS",
            description=(
                "Phân tích hành vi người tiêu dùng Việt Nam, xu hướng tìm kiếm và chiến lược "
                "tiếp thị số cho thị trường nội địa."
            ),
            domain="marketing",
            concept_id="mkt-branding-analytics",
        ),
    ),
    (
        (
            "thương mại điện tử",
            "ecommerce",
            "e-commerce",
            "tiếp thị số",
            "digital marketing",
            "marketing",
        ),
        LearningResource(
            title="Cục Thương mại điện tử và Kinh tế số (Bộ Công Thương): Báo cáo & Chính sách TMĐT",
            url="https://idea.gov.vn/",
            type="DOCS",
            description=(
                "Cổng thông tin chính thức của Bộ Công Thương về quy định thương mại điện tử, "
                "báo cáo thị trường số và kinh doanh trực tuyến tại Việt Nam."
            ),
            domain="marketing",
            concept_id="mkt-branding-analytics",
        ),
    ),
    # --- UI/UX & Graphic Design (Thiết kế) ---
    (
        (
            "figma",
            "ui/ux",
            "ui ux",
            "ui design",
            "ux design",
            "thiết kế giao diện",
            "wireframe",
            "wireframing",
            "ui prototype",
            "ux prototype",
            "figma prototype",
            "interactive prototype",
            "prototyping",
            "design system",
            "hệ thống thiết kế",
        ),
        LearningResource(
            title="Figma Official Help Center: Thiết kế Giao diện, Auto Layout & Prototyping",
            url="https://help.figma.com/hc/en-us",
            type="DOCS",
            description=(
                "Tài liệu chính thức của Figma hướng dẫn wireframe, Auto Layout, Components, "
                "Design Tokens và tạo prototype tương tác."
            ),
            domain="design",
            concept_id="des-figma-prototyping",
        ),
    ),
    (
        (
            "ui/ux",
            "ui ux",
            "ux design",
            "ux research",
            "thiết kế trải nghiệm",
            "usability testing",
            "kiểm thử khả dụng",
            "interaction design",
            "product design",
            "wireframe",
        ),
        LearningResource(
            title="Nielsen Norman Group (NN/g): Nghiên cứu UX, Kiến trúc Thông tin & Usability Testing",
            url="https://www.nngroup.com/articles/",
            type="DOCS",
            description=(
                "Kho bài nghiên cứu chuẩn ngành UX về 10 nguyên lý Heuristic, nghiên cứu người dùng, "
                "kiến trúc thông tin và kiểm thử khả dụng."
            ),
            domain="design",
            concept_id="des-uiux-fundamentals",
        ),
    ),
    (
        (
            "material design",
            "design system",
            "hệ thống thiết kế",
            "ui/ux",
            "ui ux",
            "ui design",
            "thiết kế giao diện",
            "typography",
            "color theory",
            "visual design",
            "thiết kế đồ họa",
            "graphic design",
        ),
        LearningResource(
            title="Material Design 3 (Google): Hệ thống Thiết kế, Màu sắc, Typography & Component UI",
            url="https://m3.material.io/",
            type="DOCS",
            description=(
                "Chuẩn hệ thống thiết kế Material 3 về lưới bố cục, hệ màu tương phản, "
                "typography, accessibility và thư viện thành phần giao diện."
            ),
            domain="design",
            concept_id="des-usability-systems",
        ),
    ),
    (
        (
            "human interface guidelines",
            "ui/ux",
            "ui ux",
            "ui design",
            "ux design",
            "thiết kế giao diện",
            "thiết kế trải nghiệm",
            "design system",
            "interaction design",
            "typography",
            "visual design",
            "graphic design",
            "thiết kế đồ họa",
        ),
        LearningResource(
            title="Apple Human Interface Guidelines: Chuẩn Thiết kế Giao diện & Trải nghiệm Người dùng",
            url="https://developer.apple.com/design/human-interface-guidelines",
            type="DOCS",
            description=(
                "Tài liệu hướng dẫn thiết kế giao diện đa nền tảng của Apple về bố cục, điều hướng, "
                "phản hồi tương tác và thiết kế thị giác nhất quán."
            ),
            domain="design",
            concept_id="des-usability-systems",
        ),
    ),
    # --- Business, Management & Project Management (Quản trị & Kinh doanh) ---
    (
        (
            "quản trị dự án",
            "quản lý dự án",
            "project management",
            "pmbok",
            "pmp",
            "pmi",
            "stakeholder management",
            "quản lý rủi ro dự án",
            "quản trị kinh doanh",
        ),
        LearningResource(
            title="Project Management Institute (PMI): Bộ Tiêu chuẩn Quản trị Dự án (PMBOK)",
            url="https://www.pmi.org/standards",
            type="DOCS",
            description=(
                "Hệ thống tiêu chuẩn quốc tế PMBOK về lập kế hoạch phạm vi, tiến độ, chi phí, "
                "quản lý rủi ro và các bên liên quan trong dự án."
            ),
            domain="business-management",
            concept_id="biz-project-management",
        ),
    ),
    (
        (
            "agile",
            "scrum",
            "kanban",
            "scrum master",
            "product owner",
            "product management",
            "quản trị dự án",
            "quản lý dự án",
            "project management",
        ),
        LearningResource(
            title="Atlassian Agile Coach: Hướng dẫn Agile, Scrum, Kanban & Quản lý Sản phẩm",
            url="https://www.atlassian.com/agile",
            type="TUTORIAL",
            description=(
                "Cẩm nang thực hành Agile, Scrum, Kanban, lập backlog, ước lượng sprint và "
                "điều phối nhóm phát triển sản phẩm."
            ),
            domain="business-management",
            concept_id="biz-agile-scrum",
        ),
    ),
    (
        (
            "scrum",
            "scrum master",
            "product owner",
            "agile",
            "quản trị dự án",
            "quản lý dự án",
            "project management",
        ),
        LearningResource(
            title="The Scrum Guide (Official): Khung làm việc Scrum Chuẩn cho Quản trị Dự án",
            url="https://www.scrumguides.org/scrum-guide.html",
            type="DOCS",
            description=(
                "Tài liệu chính thức định nghĩa các vai trò, sự kiện Sprint, Product Backlog "
                "và quy tắc vận hành khung quản trị dự án Scrum."
            ),
            domain="business-management",
            concept_id="biz-agile-scrum",
        ),
    ),
    (
        (
            "quản trị kinh doanh",
            "quản trị chiến lược",
            "chiến lược kinh doanh",
            "quản trị nhân sự",
            "quản trị vận hành",
            "khởi nghiệp",
            "mô hình kinh doanh",
            "business model",
            "business administration",
            "leadership",
            "kỹ năng lãnh đạo",
            "okr",
            "kpi",
            "lập kế hoạch kinh doanh",
        ),
        LearningResource(
            title="Harvard Business Review (HBR): Chiến lược Kinh doanh, Lãnh đạo & Quản trị Vận hành",
            url="https://hbr.org/",
            type="DOCS",
            description=(
                "Kho bài phân tích và khung tư duy quản trị kinh doanh, chiến lược cạnh tranh, "
                "lãnh đạo đội ngũ, OKR/KPI và quản trị tổ chức."
            ),
            domain="business-management",
            concept_id="biz-strategy-operations",
        ),
    ),
    (
        (
            "đăng ký doanh nghiệp",
            "khởi nghiệp",
            "doanh nghiệp khởi nghiệp",
            "quản trị kinh doanh",
            "lập kế hoạch kinh doanh",
            "mô hình kinh doanh",
            "quản trị vận hành",
        ),
        LearningResource(
            title="Cổng Thông tin Quốc gia về Đăng ký Doanh nghiệp: Thủ tục & Pháp lý Kinh doanh Việt Nam",
            url="https://dangkykinhdoanh.gov.vn/",
            type="DOCS",
            description=(
                "Cổng thông tin chính thức của Bộ Kế hoạch và Đầu tư về thành lập doanh nghiệp, "
                "quy định pháp lý và quản trị đăng ký kinh doanh tại Việt Nam."
            ),
            domain="business-management",
            concept_id="biz-strategy-operations",
        ),
    ),
)


_CURATED_MIN_TOKEN_SCORE = 3.0


def discover_curated_official_resources(
    *,
    query: str | None = None,
    concept_ids: Sequence[str] = (),
    unverified_concepts: Sequence[str] = (),
    target_domains: set[str] | frozenset[str] | None = None,
    limit: int = 6,
) -> list[LearningResource]:
    """Deterministically discover allowlisted official-doc resources with fail-closed domain filtering."""
    clamped_limit = max(1, min(12, int(limit)))
    search_parts = [
        str(query or "").strip(),
        *(str(c).strip() for c in concept_ids if str(c).strip()),
        *(str(u).strip() for u in unverified_concepts if str(u).strip()),
    ]
    corpus = " ".join(part for part in search_parts if part).lower()
    if not corpus:
        return []

    query_tokens = set(tokenize_meaningful_terms(corpus))
    concept_id_set = {str(c).strip().lower() for c in concept_ids if str(c).strip()}
    inferred_domains = infer_domain_context(corpus)
    effective_target_domains = (
        set(target_domains) | inferred_domains if target_domains is not None else inferred_domains
    )

    scored: list[tuple[float, LearningResource]] = []
    seen_urls: set[str] = set()
    for triggers, resource in _CURATED_TOPIC_ENTRIES:
        if not validate_official_resource_url(resource.url):
            continue
        if resource.url in seen_urls:
            continue

        is_concept_match = bool(
            resource.concept_id and resource.concept_id.lower() in concept_id_set
        )
        r_domains = resolve_resource_domains(
            domain=resource.domain,
            title=resource.title,
            concept_id=resource.concept_id,
            url=resource.url,
        )

        if not is_concept_match and not domains_compatible(effective_target_domains, r_domains):
            continue

        score = 0.0
        trigger_hits = 0
        if is_concept_match:
            score += 6.0

        for trig in triggers:
            if _matches_phrase_boundary(corpus, trig):
                trigger_hits += 1
                score += 4.0 if " " in trig else 3.0

        if query_tokens:
            res_tokens = set(
                tokenize_meaningful_terms(
                    f"{resource.title} {resource.domain} {resource.concept_id}"
                )
            )
            overlap = len(query_tokens & res_tokens)
            if overlap > 0:
                score += float(overlap) * 1.5

        if is_concept_match or trigger_hits > 0 or score >= _CURATED_MIN_TOKEN_SCORE:
            seen_urls.add(resource.url)
            scored.append((score, resource))

    scored.sort(key=lambda item: (-item[0], item[1].title))
    return [res for _, res in scored[:clamped_limit]]


def knowledge_source_to_learning_resource(source: KnowledgeSource) -> LearningResource | None:
    """Convert an INDEXED learner KnowledgeSource into a grounded LearningResource without leaking local paths."""
    if source.ingestion_status != KnowledgeIngestionStatus.INDEXED:
        return None

    title = (source.title or "").strip()
    if source.source_type == KnowledgeSourceType.URL:
        raw_url = str(
            (source.provenance_metadata or {}).get("final_url") or source.source_uri or ""
        ).strip()
        if not raw_url:
            return None
        parsed = urlsplit(raw_url)
        if parsed.scheme.lower() not in {"http", "https"}:
            return None
        try:
            host, _ = SafeUrlFetcher._validate_shape(raw_url)
        except UnsafeUrlError:
            return None
        if _is_private_or_local_host(host):
            return None
        safe_url = raw_url
        desc = "Nguồn học liệu URL đã được người học tải lên và lập chỉ mục."
    else:
        orig_name = str(
            (source.provenance_metadata or {}).get("original_filename")
            or title
            or "Tài liệu học tập"
        ).strip()
        safe_url = f"#knowledge-source-{source.id}"
        desc = f"Học liệu cá nhân đã lập chỉ mục ({source.source_type.value}): {orig_name}"
        if not title:
            title = orig_name

    if not title:
        title = "Học liệu cá nhân của bạn"

    return LearningResource(
        resource_id=f"src-{source.id.hex[:12]}",
        title=title[:255],
        url=safe_url,
        type="DOCS",
        description=desc,
        domain="learner-material",
        concept_id="",
    )


_FALLBACK_MIN_SCORE = 4.0


def match_task_fallback_resources(
    task: dict[str, Any],
    prefetched_resources: Sequence[LearningResource | dict[str, Any]],
    *,
    goal_title: str = "",
    milestone_title: str = "",
    limit: int = 3,
) -> list[dict[str, Any]]:
    """Deterministically attach matching verified prefetched resources when task resource_ids are empty."""
    if not prefetched_resources:
        return []

    task_title = str(task.get("title") or "").strip()
    task_obj = str(task.get("learning_objective") or "").strip()
    task_desc = str(task.get("description") or "").strip()
    task_concepts = {
        str(c).strip().lower() for c in (task.get("concept_ids") or ()) if str(c).strip()
    }
    task_full_text = f"{task_title} {task_obj} {task_desc}".strip()
    context_text = f"{goal_title} {milestone_title}".strip()

    task_tokens = set(tokenize_meaningful_terms(task_full_text))
    context_tokens = set(tokenize_meaningful_terms(context_text))

    task_inferred_domains = infer_domain_context(task_full_text)
    context_inferred_domains = infer_domain_context(context_text)
    text_inferred_domains = task_inferred_domains | context_inferred_domains
    target_domains = (
        text_inferred_domains
        if text_inferred_domains
        else infer_domain_context(" ".join(sorted(task_concepts)))
    )
    task_domain_phrases = matched_domain_phrases(task_full_text, domains=target_domains or None)
    ctx_domain_phrases = matched_domain_phrases(context_text, domains=target_domains or None)

    scored: list[tuple[float, dict[str, Any]]] = []
    for item in prefetched_resources:
        if isinstance(item, LearningResource):
            r_dict = item.to_dict()
        elif isinstance(item, dict):
            r_dict = dict(item)
        else:
            continue

        rid = str(r_dict.get("resource_id") or "").strip()
        r_title = str(r_dict.get("title") or "").strip()
        r_url = str(r_dict.get("url") or "").strip()
        r_desc = str(r_dict.get("description") or "").strip()
        r_domain = str(r_dict.get("domain") or "").strip().lower()
        r_cid = str(r_dict.get("concept_id") or "").strip().lower()
        if not rid or not r_title or not r_url:
            continue

        is_learner_material = r_domain == "learner-material" or rid.startswith("src-")
        is_grounded = rid.startswith("grounded_")
        is_concept_match = bool(r_cid and r_cid in task_concepts)

        r_domains = resolve_resource_domains(
            domain=r_domain,
            title=r_title,
            concept_id=r_cid,
            url=r_url,
        )
        if not is_learner_material and not is_concept_match:
            if is_grounded and r_domain not in KNOWN_CATALOG_DOMAINS:
                if (
                    target_domains
                    and r_domains
                    and not domains_compatible(target_domains, r_domains)
                ):
                    continue
            elif r_domains and not domains_compatible(target_domains, r_domains):
                continue

        title_tokens = set(tokenize_meaningful_terms(r_title))
        meta_tokens = set(tokenize_meaningful_terms(f"{r_domain} {r_cid}"))
        desc_tokens = set(tokenize_meaningful_terms(r_desc))

        task_title_overlap = len(task_tokens & title_tokens)
        task_meta_overlap = len(task_tokens & meta_tokens)
        task_desc_overlap = len(task_tokens & desc_tokens)
        ctx_title_overlap = len(context_tokens & title_tokens)
        ctx_meta_overlap = len(context_tokens & meta_tokens)

        res_domain_phrases = (
            matched_domain_phrases(f"{r_title} {r_desc}", domains=r_domains)
            if r_domains and (task_domain_phrases or ctx_domain_phrases)
            else set()
        )
        task_phrase_overlap = len(task_domain_phrases & res_domain_phrases)
        ctx_phrase_overlap = len(ctx_domain_phrases & res_domain_phrases)

        score = 0.0
        if is_concept_match:
            score += 6.0

        score += float(task_title_overlap) * 3.0
        score += float(task_meta_overlap) * 2.0
        score += min(1.5, float(task_desc_overlap) * 0.5)
        score += float(ctx_title_overlap) * 2.5
        score += float(ctx_meta_overlap) * 1.5
        score += float(task_phrase_overlap) * 3.5
        score += float(ctx_phrase_overlap) * 2.5

        if target_domains and r_domains and domains_compatible(target_domains, r_domains):
            score += 2.0 if (target_domains & r_domains) else 1.0

        if is_learner_material:
            # Grounded learner KnowledgeSources uploaded for this Goal always qualify
            score += 4.5
        elif is_grounded and (
            task_title_overlap > 0 or ctx_title_overlap > 0 or (target_domains and not r_domains)
        ):
            # Verified Tier 2 grounded resources scoped to this milestone qualify
            score += 2.0

        # Prevent single weak generic token collisions without domain/concept/grounded backing
        has_substantive_match = (
            is_concept_match
            or is_learner_material
            or (
                score >= _FALLBACK_MIN_SCORE
                and (
                    task_title_overlap > 0
                    or ctx_title_overlap > 0
                    or task_meta_overlap > 0
                    or ctx_meta_overlap > 0
                    or task_phrase_overlap > 0
                    or ctx_phrase_overlap > 0
                    or (is_grounded and score >= _FALLBACK_MIN_SCORE)
                )
            )
        )
        if has_substantive_match:
            scored.append((score, r_dict))

    scored.sort(key=lambda pair: (-pair[0], str(pair[1].get("title") or "")))
    return [dict(item) for _, item in scored[: max(1, min(3, limit))]]
