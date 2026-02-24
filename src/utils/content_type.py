"""Signal-based page type detector — no ML required."""
from __future__ import annotations

import re
from enum import Enum
from typing import Optional

from bs4 import BeautifulSoup


class PageType(str, Enum):
    article = "article"
    product = "product"
    job_post = "job_post"
    documentation = "documentation"
    table_data = "table_data"
    unknown = "unknown"


# URL pattern hints
_URL_PATTERNS: list[tuple[re.Pattern, PageType, float]] = [
    (re.compile(r"/blog/|/post/|/article/|/news/", re.I), PageType.article, 0.5),
    (re.compile(r"/product/|/shop/|/item/|/buy/", re.I), PageType.product, 0.5),
    (re.compile(r"/job/|/careers/|/position/|/opening/", re.I), PageType.job_post, 0.5),
    (re.compile(r"/docs/|/documentation/|/reference/|/api/", re.I), PageType.documentation, 0.5),
]

# JSON-LD @type → PageType mapping
_JSONLD_TYPE_MAP: dict[str, PageType] = {
    "Article": PageType.article,
    "NewsArticle": PageType.article,
    "BlogPosting": PageType.article,
    "TechArticle": PageType.documentation,
    "Product": PageType.product,
    "JobPosting": PageType.job_post,
}

# OpenGraph type → PageType mapping
_OG_TYPE_MAP: dict[str, PageType] = {
    "article": PageType.article,
    "product": PageType.product,
    "website": PageType.unknown,
}


def detect_page_type(
    html: str,
    url: str = "",
    structured_data: Optional[dict] = None,
) -> tuple[PageType, float]:
    """
    Return (PageType, confidence 0.0–1.0).

    Scoring: signals are additive; first type to cross 0.6 wins.
    Ties are broken by highest score.
    """
    scores: dict[PageType, float] = {t: 0.0 for t in PageType}

    # --- JSON-LD signals ---
    if structured_data and "json-ld" in structured_data:
        for item in structured_data["json-ld"]:
            item_type = item.get("@type", "")
            if isinstance(item_type, list):
                item_type = item_type[0] if item_type else ""
            mapped = _JSONLD_TYPE_MAP.get(item_type)
            if mapped:
                scores[mapped] += 0.7

    # --- OpenGraph signals ---
    if structured_data and "opengraph" in structured_data:
        og_type = structured_data["opengraph"].get("og:type", "")
        mapped = _OG_TYPE_MAP.get(og_type)
        if mapped and mapped != PageType.unknown:
            scores[mapped] += 0.4

    # --- URL pattern signals ---
    for pattern, page_type, weight in _URL_PATTERNS:
        if pattern.search(url):
            scores[page_type] += weight

    # --- HTML structural signals ---
    try:
        soup = BeautifulSoup(html, "lxml")

        # Article signals
        if soup.find("article"):
            scores[PageType.article] += 0.3
        if soup.find(attrs={"class": re.compile(r"post|article|blog", re.I)}):
            scores[PageType.article] += 0.2

        # Product signals
        if soup.find(attrs={"itemprop": "price"}) or soup.find(
            attrs={"class": re.compile(r"price|add-to-cart|buy", re.I)}
        ):
            scores[PageType.product] += 0.4

        # Job post signals
        if soup.find(attrs={"class": re.compile(r"job|position|apply", re.I)}):
            scores[PageType.job_post] += 0.3
        if re.search(r"apply\s+now|job\s+description|requirements:", html, re.I):
            scores[PageType.job_post] += 0.3

        # Documentation signals
        if soup.find(attrs={"class": re.compile(r"sidebar|toc|nav-docs|docs-nav", re.I)}):
            scores[PageType.documentation] += 0.3
        code_blocks = soup.find_all("pre")
        if len(code_blocks) >= 3:
            scores[PageType.documentation] += 0.3

        # Table data signals
        tables = soup.find_all("table")
        if len(tables) >= 2:
            scores[PageType.table_data] += 0.5
        elif len(tables) == 1:
            scores[PageType.table_data] += 0.2

    except Exception:
        pass

    # Exclude unknown from winner search
    candidates = {t: s for t, s in scores.items() if t != PageType.unknown}
    if not candidates or max(candidates.values()) < 0.2:
        return PageType.unknown, 0.0

    best_type = max(candidates, key=lambda t: candidates[t])
    confidence = min(candidates[best_type], 1.0)
    return best_type, round(confidence, 2)
