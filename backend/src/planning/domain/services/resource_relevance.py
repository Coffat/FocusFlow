"""Relevance and quality ranking of raw web-search hits for one learning milestone.

A reachable link is not necessarily a learning resource: search engines pad their answers with
shops, dictionaries and help pages that share a single word with the query.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from urllib.parse import urlsplit

SearchHit = tuple[str, str, str]  # url, title, snippet

_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)
_STOPWORDS: frozenset[str] = frozenset(
    """a an and are as at by for from how in into is it of on or the to via vs what with your
    basic basics advanced core introduction intro fundamentals overview guide setup using
    các và là của cho trong với về một những từ đến khi để theo cách trên hoặc bài học cơ bản
    nâng cao cốt lõi hệ thống tổng quan giới thiệu tài liệu dữ sách hướng dẫn chính thức""".split()
)
# Login walls, shops, social feeds and document mills: a learner cannot study from these.
_NON_LEARNING_HOSTS: tuple[str, ...] = (
    "facebook.com", "instagram.com", "tiktok.com", "pinterest.com", "x.com", "twitter.com",
    "linkedin.com", "reddit.com", "quora.com", "zhihu.com", "chiebukuro.yahoo.co.jp",
    "shopee.vn", "lazada.vn", "tiki.vn", "ebay.com", "studocu.com", "studocu.vn", "scribd.com",
    "coursehero.com", "chegg.com", "123docz.net", "slideshare.net", "teachy.ai", "gate.com",
    "play.google.com", "support.google.com", "support.microsoft.com", "merriam-webster.com",
    "dictionary.cambridge.org", "thefreedictionary.com", "wiktionary.org", "imdb.com", "ebc.com",
)  # fmt: skip
_AUTHORITY_RE = re.compile(
    r"(\.edu(\.[a-z]{2})?$|\.ac\.[a-z]{2}$|\.gov(\.[a-z]{2})?$|^docs?\.|^developer\.|^learn\."
    r"|readthedocs\.io$|(^|\.)wikipedia\.org$|(^|\.)wikibooks\.org$|(^|\.)openstax\.org$"
    r"|(^|\.)khanacademy\.org$|(^|\.)freecodecamp\.org$)"
)
# Pages listing many topics: the learner still has to find the lesson.
_INDEX_PATH_RE = re.compile(
    r"(^|/)(list-of-[\w-]+|[\w-]*dictionary[\w-]*|preparation-resources|resources(/[a-z]+)?)$",
    re.IGNORECASE,
)
# Scanned copies of whole books and files leaked from a shop's paid downloads.
_PIRATED_PATH_RE = re.compile(r"^/stream/|/woocommerce_uploads/", re.IGNORECASE)
_TOOL_PAGE_RE = re.compile(
    r"calculator|may-tinh|cong-cu|/templates?/|/platform/|roleplay-scenarios|/scenarios/",
    re.IGNORECASE,
)
_BLOG_PATH_RE = re.compile(r"/(blogs?|tin-tuc|news)/", re.IGNORECASE)
_LANDING_PATHS: frozenset[str] = frozenset(
    {
        "",
        "index.html",
        "index.htm",
        "home",
        "docs",
        "en",
        "vi",
        "learn",
        "articles",
        "blog",
        "std",
        "doc/stable",
    }
)
_MIN_TERM_HITS = 2
_MIN_TERM_SHARE = 0.25


def is_landing_page(url: str) -> bool:
    """True when the link opens a front page or a directory instead of a page on the topic."""
    parts = urlsplit(url)
    path = parts.path.strip("/").lower()
    return not parts.query and (path in _LANDING_PATHS or bool(_INDEX_PATH_RE.search(path)))


def _terms(text: str) -> set[str]:
    return {
        w
        for w in (m.group(0).lower() for m in _WORD_RE.finditer(text or ""))
        if len(w) > 1 and not w.isdigit() and w not in _STOPWORDS
    }


def is_on_topic(title: str, url: str, *, milestone_title: str, concepts: Sequence[str]) -> bool:
    """True when a catalog entry names what the milestone teaches, not just its field."""
    if is_landing_page(url):
        return False
    entry = _terms(f"{title} {urlsplit(url).path}")
    if any(terms and terms <= entry for terms in map(_terms, concepts)):
        return True
    return len(_terms(milestone_title) & entry) >= _MIN_TERM_HITS


def uncovered_topics(
    outcomes: Sequence[str], *, milestone_title: str, concepts: Sequence[str], limit: int
) -> list[str]:
    """Outcomes the milestone's own name says least about: a search by name would miss them."""
    known = _terms(" ".join([milestone_title, *concepts]))
    scored = [
        (len(terms & known) / len(terms), index, text)
        for index, text in enumerate(outcomes)
        if (terms := _terms(text))
    ]
    return [text for _, _, text in sorted(scored)[: max(0, limit)]]


def _is_non_learning_host(host: str) -> bool:
    return any(host == h or host.endswith(f".{h}") for h in _NON_LEARNING_HOSTS)


def rank_learning_hits(
    hits: Sequence[SearchHit],
    *,
    milestone_title: str,
    concepts: Sequence[str],
    require_match: bool = True,
) -> list[SearchHit]:
    """Drop unusable hits, then put the most specific, trustworthy pages first.

    ``require_match`` also drops hits sharing too few terms with the milestone. Keep it for
    keyword engines; a semantic engine already judged relevance, often across languages.
    """
    title_terms = _terms(milestone_title)
    all_terms = title_terms | _terms(" ".join(concepts))
    if not all_terms:
        return list(hits)
    # A short milestone name ("Ownership and Borrowing") leaves only a word or two to match.
    needed = (
        1
        if len(all_terms) <= _MIN_TERM_HITS
        else max(_MIN_TERM_HITS, round(len(title_terms) * _MIN_TERM_SHARE))
    )
    scored: list[tuple[float, int, SearchHit]] = []
    for position, hit in enumerate(hits):
        url, title, snippet = hit
        host = (urlsplit(url).hostname or "").lower().rstrip(".")
        path = urlsplit(url).path
        if not host or _is_non_learning_host(host) or _PIRATED_PATH_RE.search(path):
            continue
        in_title = all_terms & _terms(f"{title} {urlsplit(url).path}")
        found = in_title | (all_terms & _terms(snippet))
        if require_match:
            if len(found) < needed or not in_title:
                continue
            score = 2.0 * len(in_title) + len(found)
        else:
            score = min(4.0, float(len(in_title))) - 0.3 * position
        if _AUTHORITY_RE.search(host):
            score += 3.0
        if _BLOG_PATH_RE.search(path):
            score -= 1.0
        if _TOOL_PAGE_RE.search(path):
            score -= 3.0
        if is_landing_page(url):
            score -= 6.0
        scored.append((-score, position, hit))
    scored.sort(key=lambda row: (row[0], row[1]))
    return [hit for _, _, hit in scored]


__all__ = ["SearchHit", "is_landing_page", "is_on_topic", "rank_learning_hits", "uncovered_topics"]
