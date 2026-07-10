from __future__ import annotations

import browser as browser_module
from core import (
    ArticleSummary,
    WIKI_RESULTS_PER_PAGE,
    normalize_wiki_article,
    parse_wiki_article,
    parse_wiki_search,
    wiki_article_url,
    wiki_search_url,
)

_CONTENT_SELECTOR = "#mw-content-text"
_MAX_SEARCH_PAGES = 15
_TARGET = "the FreeCAD wiki"


def search_wiki(
    keywords: list[str], limit: int
) -> tuple[list[ArticleSummary], int | None, int]:
    collected: list[ArticleSummary] = []
    seen_ids: set[str] = set()
    total_found: int | None = None
    pages_scanned = 0
    max_pages = min(_MAX_SEARCH_PAGES, (limit // WIKI_RESULTS_PER_PAGE) + 2)

    with browser_module.session(_TARGET) as page:
        for page_index in range(max_pages):
            offset = page_index * WIKI_RESULTS_PER_PAGE
            content = browser_module.navigate(
                page, wiki_search_url(keywords, offset), _CONTENT_SELECTOR
            )
            summaries, total, has_next = parse_wiki_search(content)
            pages_scanned += 1
            if total is not None:
                total_found = total
            if not summaries:
                break
            for summary in summaries:
                if summary.id in seen_ids:
                    continue
                seen_ids.add(summary.id)
                collected.append(summary)
                if len(collected) >= limit:
                    break
            if len(collected) >= limit or not has_next:
                break

    return collected[:limit], total_found, pages_scanned


def fetch_article(article: str) -> tuple[str, str, str]:
    normalized = normalize_wiki_article(article)
    url = wiki_article_url(normalized)
    with browser_module.session(_TARGET) as page:
        content = browser_module.navigate(page, url, _CONTENT_SELECTOR)
    title, text = parse_wiki_article(content)
    return title or normalized, url, text
