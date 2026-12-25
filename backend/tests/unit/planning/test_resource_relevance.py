"""Web-search hits must be about the milestone, not merely reachable."""

from __future__ import annotations

import pytest

from src.planning.domain.services.resource_relevance import (
    is_landing_page,
    is_on_topic,
    rank_learning_hits,
    uncovered_topics,
)
from src.planning.infrastructure.adapters.grounded_resource_discovery import _build_search_query

_SVD = "Singular Value Decomposition & Matrix Norms"


def _urls(hits: list[tuple[str, str, str]], **kwargs: bool) -> list[str]:
    ranked = rank_learning_hits(hits, milestone_title=_SVD, concepts=["Eckart-Young"], **kwargs)
    return [url for url, _, _ in ranked]


def test_hits_sharing_one_word_with_the_milestone_are_dropped() -> None:
    hits = [
        ("https://www.singular.net/", "Marketing Attribution", "Singular analytics"),
        ("https://food.example/top-dishes", "Top 100 dishes", ""),
        ("https://math.example.edu/svd.pdf", "Singular value decomposition", "matrix norms"),
    ]
    assert _urls(hits) == ["https://math.example.edu/svd.pdf"]


@pytest.mark.parametrize("require_match", [True, False])
def test_document_mills_and_social_feeds_are_never_used(require_match: bool) -> None:
    title = "Singular value decomposition matrix norms"
    hits = [
        ("https://www.studocu.vn/vn/document/svd", title, ""),
        ("https://m.facebook.com/posts/svd", title, ""),
        ("https://blog.example.com/svd", title, ""),
    ]
    assert _urls(hits, require_match=require_match) == ["https://blog.example.com/svd"]


def test_specific_and_authoritative_pages_come_before_front_pages() -> None:
    title = "Singular value decomposition matrix"
    hits = [
        ("https://svd.example.com/", title, ""),
        ("https://blog.example.com/svd", title, ""),
        ("https://ocw.mit.edu/courses/svd-notes", title, ""),
    ]
    assert _urls(hits) == [
        "https://ocw.mit.edu/courses/svd-notes",
        "https://blog.example.com/svd",
        "https://svd.example.com/",
    ]


def test_semantic_engine_hits_in_another_language_are_kept() -> None:
    hits = [("https://vi.example.org/phan-ra-ma-tran", "Phân rã ma trận", "")]
    assert _urls(hits, require_match=False) == [hits[0][0]]
    assert _urls(hits) == []


def test_front_page_detection() -> None:
    assert is_landing_page("https://owasp.org/")
    assert is_landing_page("https://doc.rust-lang.org/std/")
    assert not is_landing_page("https://owasp.org/www-project-top-ten/")


def test_catalog_keys_become_words_in_the_search_query() -> None:
    query = _build_search_query(
        goal_title="", milestone_title="Burp Suite", concepts=["http-rest-fundamentals"]
    )
    assert query == "Burp Suite http rest fundamentals"


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Tài liệu Python Asyncio & Concurrency Guide", False),
        ("Python Data Structures & Comprehensions", True),
    ],
)
def test_catalog_entry_must_name_the_topic_not_just_the_field(title: str, expected: bool) -> None:
    assert (
        is_on_topic(
            title,
            "https://example.org/guide/page",
            milestone_title="Cấu trúc Dữ liệu Python và Comprehensions",
            concepts=["py-collections-comprehensions"],
        )
        is expected
    )


def test_outcomes_missing_from_the_milestone_name_are_searched_first() -> None:
    outcomes = [
        "Explain the Bretton Woods monetary system",
        "Describe the UN Security Council veto",
    ]
    topics = uncovered_topics(
        outcomes, milestone_title="Bretton Woods system", concepts=["monetary system"], limit=1
    )
    assert topics == ["Describe the UN Security Council veto"]


def test_company_blog_ranks_behind_an_equally_relevant_page() -> None:
    hits = [
        ("https://shop.example/blog/svd", "Singular value decomposition", "matrix norms"),
        ("https://notes.example/svd", "Singular value decomposition", "matrix norms"),
    ]
    assert _urls(hits)[0] == "https://notes.example/svd"


@pytest.mark.parametrize(
    "url",
    [
        "https://www.ifrs.org/issued-standards/list-of-standards/",
        "https://www.investopedia.com/financial-term-dictionary-4769738",
        "https://corporatefinanceinstitute.com/resources/accounting/",
    ],
)
def test_topic_directories_are_not_lessons(url: str) -> None:
    assert is_landing_page(url)


def test_article_under_resources_is_still_a_lesson() -> None:
    assert not is_landing_page("https://present.partners/resources/storytelling-for-boards")


def test_pirated_copies_are_dropped_and_tools_rank_last() -> None:
    title = "Singular value decomposition"
    hits = [
        ("https://archive.org/stream/book/full.txt", title, "matrix norms"),
        ("https://shop.example/wp-content/uploads/woocommerce_uploads/a.pdf", title, ""),
        ("https://tool.example/svd-calculator", title, "matrix norms"),
        ("https://notes.example/svd", title, "matrix norms"),
    ]
    assert _urls(hits) == ["https://notes.example/svd", "https://tool.example/svd-calculator"]
