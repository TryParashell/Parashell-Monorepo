from __future__ import annotations

import browser as browser_module
from core import (
    ArticleSummary,
    FORUM_RESULTS_PER_PAGE,
    forum_search_url,
    forum_topic_url,
    forum_topic_url_by_post,
    parse_forum_search,
    parse_forum_topic,
)

_CONTENT_SELECTOR = "#page-body"
_MAX_SEARCH_PAGES = 15
_TARGET = "the FreeCAD forum"


def search_forum(
    keywords: list[str], limit: int
) -> tuple[list[ArticleSummary], int | None, int]:
    collected: list[ArticleSummary] = []
    seen_ids: set[str] = set()
    total_found: int | None = None
    pages_scanned = 0
    max_pages = min(_MAX_SEARCH_PAGES, (limit // FORUM_RESULTS_PER_PAGE) + 2)

    with browser_module.session(_TARGET) as page:
        for page_index in range(max_pages):
            start = page_index * FORUM_RESULTS_PER_PAGE
            content = browser_module.navigate(
                page, forum_search_url(keywords, start), _CONTENT_SELECTOR
            )
            summaries, total = parse_forum_search(content)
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
            if len(collected) >= limit:
                break
            if total_found is not None and start + len(summaries) >= total_found:
                break

    return collected[:limit], total_found, pages_scanned


def fetch_topic(
    kind: str, article_id: str, limit: int, page_number: int
) -> tuple[str, list[dict[str, str]], int | None, bool, str]:
    start = (page_number - 1) * FORUM_RESULTS_PER_PAGE
    if kind == "post":
        base_url = forum_topic_url_by_post(article_id)
    else:
        base_url = forum_topic_url(article_id)
    if start > 0 and kind == "topic":
        url = base_url + f"&start={start}"
    else:
        url = base_url

    with browser_module.session(_TARGET) as page:
        content = browser_module.navigate(page, url, _CONTENT_SELECTOR)

    title, posts, total_posts, has_next = parse_forum_topic(content)
    return title, posts[:limit], total_posts, has_next, url
