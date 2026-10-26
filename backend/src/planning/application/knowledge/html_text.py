"""Reduce fetched/uploaded HTML pages to readable text sections for RAG chunking.

Stdlib-only (``html.parser``): drops non-content markup (head, script/style, navigation,
header/footer, forms), prefers ``<main>``/``<article>`` when the page has them, keeps code
blocks verbatim, decodes entities, and splits sections on ``<h1>``..``<h6>`` headings.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser

_HTML_SNIFF_RE = re.compile(
    r"^\s*(?:<\?xml[^>]*>\s*)?(?:<!--.*?-->\s*)*<(?:!doctype\s+html|html[\s>]|head[\s>]|body[\s>])",
    re.IGNORECASE | re.DOTALL,
)
_BODY_TAG_RE = re.compile(r"<body[\s>]", re.IGNORECASE)
_SNIFF_WINDOW = 4096

_SKIP_TAGS = frozenset(
    {
        "head",
        "script",
        "style",
        "noscript",
        "template",
        "svg",
        "nav",
        "header",
        "footer",
        "aside",
        "form",
        "button",
        "select",
        "iframe",
        "canvas",
        "object",
    }
)
_VOID_TAGS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "source",
        "track",
        "wbr",
    }
)
_CONTENT_ROOT_TAGS = frozenset({"main", "article"})
_HEADING_TAGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})
_BLOCK_TAGS = frozenset(
    {
        "p",
        "div",
        "section",
        "li",
        "ul",
        "ol",
        "dl",
        "dt",
        "dd",
        "tr",
        "table",
        "blockquote",
        "pre",
        "br",
        "hr",
        "figure",
        "figcaption",
    }
)
_SKIP_CLASS_MARKERS = ("headerlink",)
_WHITESPACE_RE = re.compile(r"\s+")
_HEADING_TRAILER_RE = re.compile(r"[\s#¶]+$")


@dataclass(frozen=True, slots=True)
class HtmlSection:
    text: str
    title: str | None


def looks_like_html(text: str) -> bool:
    """Return True only for documents that are HTML pages, not prose containing '<'."""
    window = text[:_SNIFF_WINDOW].lstrip("﻿")
    return bool(_HTML_SNIFF_RE.match(window) or _BODY_TAG_RE.search(window))


class _ContentParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_stack: list[str] = []
        self._content_root_depth = 0
        self._pre_depth = 0
        self._heading_tag: str | None = None
        self._heading_buffer: list[str] = []
        # Events: (kind, value, inside_content_root); kind in {"text", "break", "heading"}.
        self.events: list[tuple[str, str, bool]] = []

    def _emit(self, kind: str, value: str = "") -> None:
        self.events.append((kind, value, self._content_root_depth > 0))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _VOID_TAGS:
            if not self._skip_stack and tag in _BLOCK_TAGS:
                self._emit("break")
            return
        if self._skip_stack:
            if tag == self._skip_stack[-1] or tag in _SKIP_TAGS:
                self._skip_stack.append(tag)
            return
        css_class = next((value or "" for name, value in attrs if name == "class"), "")
        if tag in _SKIP_TAGS or any(marker in css_class for marker in _SKIP_CLASS_MARKERS):
            self._skip_stack.append(tag)
            return
        if tag in _CONTENT_ROOT_TAGS:
            self._content_root_depth += 1
        if tag == "pre":
            self._pre_depth += 1
        if tag in _HEADING_TAGS:
            self._heading_tag = tag
            self._heading_buffer = []
        elif tag in _BLOCK_TAGS:
            self._emit("break")

    def handle_endtag(self, tag: str) -> None:
        if self._skip_stack:
            if tag == self._skip_stack[-1]:
                self._skip_stack.pop()
            return
        if tag in _CONTENT_ROOT_TAGS and self._content_root_depth > 0:
            self._content_root_depth -= 1
        if tag == "pre" and self._pre_depth > 0:
            self._pre_depth -= 1
        if tag in _HEADING_TAGS and self._heading_tag == tag:
            title = _WHITESPACE_RE.sub(" ", "".join(self._heading_buffer)).strip()
            title = _HEADING_TRAILER_RE.sub("", title)
            self._heading_tag = None
            self._heading_buffer = []
            if title:
                self._emit("heading", title)
        elif tag in _BLOCK_TAGS:
            self._emit("break")

    def handle_data(self, data: str) -> None:
        if self._skip_stack or not data:
            return
        if self._heading_tag is not None:
            self._heading_buffer.append(data)
            return
        self._emit("text", data if self._pre_depth > 0 else _WHITESPACE_RE.sub(" ", data))


def _clean_block(parts: list[str]) -> str:
    lines = (line.strip() for line in "".join(parts).splitlines())
    return "\n".join(line for line in lines if line)


def html_to_sections(html: str) -> list[HtmlSection]:
    """Convert an HTML page into readable text sections split by headings."""
    parser = _ContentParser()
    parser.feed(html)
    parser.close()

    has_root_content = any(
        in_root and kind == "text" and value.strip() for kind, value, in_root in parser.events
    )
    events = [event for event in parser.events if event[2] or not has_root_content]

    sections: list[HtmlSection] = []
    title: str | None = None
    buffer: list[str] = []
    for kind, value, _ in events:
        if kind == "heading":
            text = _clean_block(buffer)
            if text:
                sections.append(HtmlSection(text=text, title=title))
            title = value
            buffer = []
        elif kind == "break":
            buffer.append("\n")
        else:
            buffer.append(value)
    text = _clean_block(buffer)
    if text:
        sections.append(HtmlSection(text=text, title=title))
    return sections
