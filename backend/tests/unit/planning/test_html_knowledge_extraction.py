"""Regression: URL/HTML knowledge sources were chunked as raw markup (real-run finding).

Fetched `text/html` pages are typed as TXT, and the TXT path stored the HTML verbatim, so
84/84 chunks of two real pandas docs pages contained tags and only ~22-25% of characters
were readable text. HTML must be reduced to readable text sections before chunking.
"""

import pytest

from src.planning.application.knowledge.document_extractor import DocumentExtractor
from src.planning.application.knowledge.semantic_chunker import SemanticChunker
from src.planning.domain.models.knowledge_source import KnowledgeSourceType

SPHINX_LIKE_PAGE = """<!DOCTYPE html>
<html lang="en" data-content_root="../">
<head>
  <meta charset="utf-8" />
  <title>10 minutes to pandas &#8212; pandas documentation</title>
  <style>.bd-sidebar { display: none; }</style>
  <script>window.dataLayer = []; function gtag(){}</script>
</head>
<body>
  <a class="skip-link" href="#main-content">Skip to main content</a>
  <nav class="bd-header navbar"><ul><li><a href="/install">Getting started</a></li>
    <li><a href="/reference">API reference</a></li></ul></nav>
  <div class="bd-sidebar-primary"><nav><a href="/io">IO tools (text, CSV, HDF5, …)</a></nav></div>
  <main id="main-content">
    <article class="bd-article">
      <section id="intro">
        <h1>10 minutes to pandas<a class="headerlink" href="#intro" title="Link">#</a></h1>
        <p>This is a short introduction to pandas, geared mainly for new users &amp; analysts.</p>
      </section>
      <section id="grouping">
        <h2>Grouping<a class="headerlink" href="#grouping">#</a></h2>
        <p>By &#8220;group by&#8221; we are referring to split-apply-combine.</p>
        <div class="highlight"><pre><span class="n">df</span><span class="o">.</span><span class="n">groupby</span><span class="p">(</span><span class="s2">"A"</span><span class="p">)</span><span class="o">.</span><span class="n">sum</span><span class="p">()</span>
<span class="go">   C  D</span>
</pre></div>
      </section>
    </article>
  </main>
  <footer class="bd-footer"><p>&#169; 2024 pandas via NumFOCUS, Inc. Hosted by OVHcloud.</p></footer>
  <script src="/_static/scripts/bootstrap.js"></script>
</body>
</html>
"""


async def _extract(content: str) -> list:
    return await DocumentExtractor().extract(content.encode("utf-8"), KnowledgeSourceType.TXT)


@pytest.mark.asyncio
async def test_html_page_is_reduced_to_readable_text_without_markup() -> None:
    sections = await _extract(SPHINX_LIKE_PAGE)
    text = "\n".join(s.text for s in sections)

    assert sections
    assert "<" not in text and "class=" not in text
    assert "split-apply-combine" in text
    assert "new users & analysts" in text  # entities decoded
    assert "“group by”" in text


@pytest.mark.asyncio
async def test_html_boilerplate_is_dropped_and_code_examples_kept() -> None:
    sections = await _extract(SPHINX_LIKE_PAGE)
    text = "\n".join(s.text for s in sections)

    for boilerplate in (
        "window.dataLayer",
        "display: none",
        "Skip to main content",
        "API reference",
        "IO tools",
        "NumFOCUS",
        "pandas documentation",  # <title> belongs to <head>, not content
    ):
        assert boilerplate not in text
    assert 'df.groupby("A").sum()' in text


@pytest.mark.asyncio
async def test_html_headings_become_section_titles() -> None:
    sections = await _extract(SPHINX_LIKE_PAGE)

    titles = [s.section_title for s in sections]
    assert "10 minutes to pandas" in titles
    assert "Grouping" in titles
    grouping = next(s for s in sections if s.section_title == "Grouping")
    assert "split-apply-combine" in grouping.text
    assert not any(t and t.endswith("#") for t in titles)


@pytest.mark.asyncio
async def test_html_without_main_or_article_falls_back_to_body() -> None:
    page = (
        "<html><head><title>T</title></head><body><nav>Menu</nav>"
        "<h2>Missing values</h2><p>Use <code>df.fillna(0)</code> to fill NaN.</p>"
        "</body></html>"
    )
    sections = await _extract(page)
    text = "\n".join(s.text for s in sections)

    assert "df.fillna(0)" in text
    assert "Menu" not in text
    assert sections[0].section_title == "Missing values"


@pytest.mark.asyncio
async def test_html_with_only_boilerplate_yields_no_sections() -> None:
    page = "<html><head><script>x()</script></head><body><nav>Home</nav></body></html>"
    assert await _extract(page) == []


@pytest.mark.asyncio
async def test_plain_text_with_angle_brackets_is_not_treated_as_html() -> None:
    raw = "So sánh: a < b và b > c.\nDùng df[df['x'] > 0] để lọc."
    sections = await _extract(raw)

    assert len(sections) == 1
    assert sections[0].text == raw.strip()


@pytest.mark.asyncio
async def test_chunks_from_html_page_contain_no_markup() -> None:
    sections = await _extract(SPHINX_LIKE_PAGE)
    chunks = SemanticChunker().chunk(sections)

    assert chunks
    assert all("<span" not in c.content and "<div" not in c.content for c in chunks)
