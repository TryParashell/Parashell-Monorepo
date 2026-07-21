from __future__ import annotations

from enum import Enum
from urllib.parse import parse_qs, quote_plus, urljoin, urlparse

from lxml import html as lxml_html
from pydantic import BaseModel, ConfigDict, Field

TRUNCATE_DEFAULT = 8096
TRUNCATE_MAX = 200_000
FORUM_BASE = "https://forum.freecad.org/"
FORUM_RESULTS_PER_PAGE = 10
WIKI_BASE = "https://wiki.freecad.org/"
WIKI_RESULTS_PER_PAGE = 20
MAX_SOURCES = 25
MAX_KEYWORDS = 25
MAX_LIMIT = 100
DEFAULT_LIMIT = 20


class HubbleError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class Source(str, Enum):
    parashell_docs = "parashell-docs"
    existing_freecad_docs = "existing-freecad-docs"
    freecad_forum = "freecad-forum"


class GatherContextRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source: str = Field(min_length=1, max_length=1000)
    keywords: str = Field(min_length=1, max_length=1000)
    limit: int = Field(default=DEFAULT_LIMIT, ge=1, le=MAX_LIMIT)

    def parsed_sources(self) -> list[Source]:
        raw = [item.strip() for item in self.source.split(",") if item.strip()]
        if not raw:
            raise HubbleError(422, "source must contain at least one value")
        if len(raw) > MAX_SOURCES:
            raise HubbleError(422, f"source accepts at most {MAX_SOURCES} values")
        seen: list[Source] = []
        for item in raw:
            try:
                value = Source(item)
            except ValueError as exc:
                allowed = ", ".join(source.value for source in Source)
                raise HubbleError(
                    422, f"unknown source '{item}'; allowed values are {allowed}"
                ) from exc
            if value not in seen:
                seen.append(value)
        return seen

    def parsed_keywords(self) -> list[str]:
        raw = [item.strip() for item in self.keywords.split(",") if item.strip()]
        if not raw:
            raise HubbleError(422, "keywords must contain at least one value")
        if len(raw) > MAX_KEYWORDS:
            raise HubbleError(422, f"keywords accepts at most {MAX_KEYWORDS} values")
        return raw


class GetArticleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source: str = Field(min_length=1, max_length=60)
    article: str = Field(min_length=1, max_length=2000)
    char_limit_overide: bool = False
    limit: int = Field(default=DEFAULT_LIMIT, ge=1, le=MAX_LIMIT)
    page: int = Field(default=1, ge=1, le=10_000)

    def parsed_source(self) -> Source:
        try:
            return Source(self.source.strip())
        except ValueError as exc:
            allowed = ", ".join(source.value for source in Source)
            raise HubbleError(
                422, f"unknown source '{self.source}'; allowed values are {allowed}"
            ) from exc


class ArticleSummary(BaseModel):
    id: str
    title: str
    summary: str
    url: str
    metadata: dict[str, str] = Field(default_factory=dict)


class SourceResult(BaseModel):
    source: str
    available: bool
    items: list[ArticleSummary] = Field(default_factory=list)
    total_found: int | None = None
    returned: int = 0
    pages_scanned: int | None = None
    message: str | None = None


class GatherContextResult(BaseModel):
    keywords: list[str]
    limit: int
    results: list[SourceResult]


class ArticlePagination(BaseModel):
    total_posts: int | None = None
    page: int
    returned: int
    has_next: bool
    next_page: int | None = None


class GetArticleResult(BaseModel):
    source: str
    article: str
    title: str
    url: str
    content: str
    truncated: bool
    char_limit: int
    full_length: int
    available: bool = True
    pagination: ArticlePagination | None = None
    message: str | None = None


def truncate_text(text: str, override: bool) -> tuple[str, bool, int, int]:
    limit = TRUNCATE_MAX if override else TRUNCATE_DEFAULT
    full_length = len(text)
    if full_length <= limit:
        return text, False, limit, full_length
    remaining = full_length - limit
    marker = (
        "\n\n[Truncated: showing "
        + str(limit)
        + " of "
        + str(full_length)
        + " total characters ("
        + str(remaining)
        + " not shown). "
    )
    if override:
        marker += (
            "This is already the maximum "
            + str(TRUNCATE_MAX)
            + "-character response; the full document is larger and cannot be "
            + "returned in one call.]"
        )
    else:
        marker += (
            "Set char_limit_overide=true to retrieve up to "
            + str(TRUNCATE_MAX)
            + " characters — check the total above first to judge whether pulling "
            + "the whole thing is worthwhile.]"
        )
    return text[:limit] + marker, True, limit, full_length


def _clean(node) -> str:
    if node is None:
        return ""
    return " ".join(node.text_content().split())


def _query_id(href: str, key: str) -> str | None:
    if not href:
        return None
    query = urlparse(href).query
    values = parse_qs(query).get(key)
    if values and values[0].strip():
        return values[0].strip()
    return None


def _absolute(href: str) -> str:
    if not href:
        return ""
    return urljoin(FORUM_BASE, href.lstrip("."))


def forum_topic_url(topic_id: str) -> str:
    return urljoin(FORUM_BASE, f"viewtopic.php?t={topic_id}")


def forum_topic_url_by_post(post_id: str) -> str:
    return urljoin(FORUM_BASE, f"viewtopic.php?p={post_id}#p{post_id}")


def forum_search_url(keywords: list[str], start: int) -> str:
    joined = ",".join(keywords)
    encoded = joined.replace(" ", "+")
    url = urljoin(FORUM_BASE, f"search.php?keywords={encoded}")
    if start > 0:
        url += f"&start={start}"
    return url


def parse_forum_search(page_html: str) -> tuple[list[ArticleSummary], int | None]:
    tree = lxml_html.fromstring(page_html)
    summaries: list[ArticleSummary] = []
    for block in tree.cssselect("div.search.post"):
        title_nodes = block.cssselect("div.postbody h3 a")
        if not title_nodes:
            continue
        title_node = title_nodes[0]
        href = title_node.get("href", "")
        post_id = _query_id(href, "p")
        topic_id = None
        forum_name = ""
        replies = ""
        views = ""
        date = ""
        for dd in block.cssselect("dl.postprofile dd"):
            label = _clean(dd)
            if label.startswith("Topic:"):
                topic_links = dd.cssselect("a")
                if topic_links:
                    topic_id = _query_id(topic_links[0].get("href", ""), "t")
            elif label.startswith("Forum:"):
                forum_links = dd.cssselect("a")
                if forum_links:
                    forum_name = _clean(forum_links[0])
            elif label.startswith("Replies:"):
                replies = label.split(":", 1)[1].strip()
            elif label.startswith("Views:"):
                views = label.split(":", 1)[1].strip()
            elif "search-result-date" in (dd.get("class") or ""):
                date = label
        author_nodes = block.cssselect("dl.postprofile dt.author a.username")
        author = _clean(author_nodes[0]) if author_nodes else ""
        content_nodes = block.cssselect("div.postbody div.content")
        summary = _clean(content_nodes[0]) if content_nodes else ""

        identifier = ""
        if topic_id:
            identifier = f"topic:{topic_id}"
        elif post_id:
            identifier = f"post:{post_id}"
        else:
            continue

        metadata = {
            "forum": forum_name,
            "author": author,
            "replies": replies,
            "views": views,
            "date": date,
        }
        if post_id:
            metadata["post_id"] = post_id
        if topic_id:
            metadata["topic_id"] = topic_id

        summaries.append(
            ArticleSummary(
                id=identifier,
                title=_clean(title_node),
                summary=summary,
                url=_absolute(href),
                metadata={k: v for k, v in metadata.items() if v},
            )
        )

    total = None
    pagination_nodes = tree.cssselect("div.pagination")
    if pagination_nodes:
        text = _clean(pagination_nodes[0])
        marker = "Search found "
        if marker in text:
            digits = ""
            for char in text[text.index(marker) + len(marker) :]:
                if char.isdigit():
                    digits += char
                else:
                    break
            if digits:
                total = int(digits)
    return summaries, total


def parse_forum_topic(
    page_html: str,
) -> tuple[str, list[dict[str, str]], int | None, bool]:
    tree = lxml_html.fromstring(page_html)
    posts: list[dict[str, str]] = []
    title = ""
    for post in tree.cssselect("div.post.has-profile"):
        post_dom_id = post.get("id", "")
        post_id = post_dom_id[1:] if post_dom_id.startswith("p") else post_dom_id
        author_nodes = post.cssselect("dl.postprofile a.username")
        author = _clean(author_nodes[0]) if author_nodes else ""
        title_nodes = post.cssselect("div.postbody h3 a")
        post_title = _clean(title_nodes[0]) if title_nodes else ""
        if not title and post_title:
            title = post_title
        time_nodes = post.cssselect("p.author time")
        posted_at = ""
        if time_nodes:
            posted_at = time_nodes[0].get("datetime", "") or _clean(time_nodes[0])
        content_nodes = post.cssselect("div.postbody div.content")
        content = _clean(content_nodes[0]) if content_nodes else ""
        posts.append(
            {
                "post_id": post_id,
                "author": author,
                "posted_at": posted_at,
                "title": post_title,
                "content": content,
            }
        )

    total_posts = None
    has_next = False
    pagination_nodes = tree.cssselect("div.pagination")
    if pagination_nodes:
        text = _clean(pagination_nodes[0])
        digits = ""
        for char in text:
            if char.isdigit():
                digits += char
            else:
                break
        if digits:
            total_posts = int(digits)
        has_next = bool(tree.cssselect("li.arrow.next a"))
    return title, posts, total_posts, has_next


def render_forum_posts(posts: list[dict[str, str]]) -> str:
    blocks: list[str] = []
    for post in posts:
        header = f"### {post['author']}"
        if post["posted_at"]:
            header += f" — {post['posted_at']}"
        body = post["content"] or "(no text content)"
        blocks.append(header + "\n" + body)
    return "\n\n".join(blocks)


def normalize_forum_article(article: str) -> tuple[str, str]:
    value = article.strip()
    lowered = value.lower()
    if lowered.startswith("topic:"):
        return "topic", value.split(":", 1)[1].strip()
    if lowered.startswith("post:"):
        return "post", value.split(":", 1)[1].strip()
    if lowered.startswith("t="):
        return "topic", value[2:].strip()
    if lowered.startswith("p="):
        return "post", value[2:].strip()
    if value.startswith("http") or value.startswith("./") or "viewtopic.php" in value:
        topic_id = _query_id(value, "t")
        if topic_id:
            return "topic", topic_id
        post_id = _query_id(value, "p")
        if post_id:
            return "post", post_id
    if value.isdigit():
        return "topic", value
    raise HubbleError(
        422,
        "freecad-forum article must be a topic id (e.g. 'topic:96658' or '96658'), "
        "a post id (e.g. 'post:824079'), or a viewtopic URL",
    )


def rank_summaries(
    summaries: list[ArticleSummary], keywords: list[str], limit: int
) -> list[ArticleSummary]:
    lowered = [keyword.lower() for keyword in keywords]

    def score(summary: ArticleSummary) -> int:
        title = summary.title.lower()
        body = summary.summary.lower()
        url = summary.url.lower()
        total = 0
        for keyword in lowered:
            total += title.count(keyword) * 5
            total += body.count(keyword) * 2
            total += url.count(keyword)
        return total

    ranked = sorted(summaries, key=score, reverse=True)
    return ranked[:limit]


def parse_docs_index(text: str) -> list[ArticleSummary]:
    summaries: list[ArticleSummary] = []
    seen: set[str] = set()
    for line in text.splitlines():
        stripped = line.strip()
        if "[" not in stripped or "](" not in stripped:
            continue
        try:
            title_start = stripped.index("[") + 1
            title_end = stripped.index("]", title_start)
            url_start = stripped.index("(", title_end) + 1
            url_end = stripped.index(")", url_start)
        except ValueError:
            continue
        title = stripped[title_start:title_end].strip()
        url = stripped[url_start:url_end].strip()
        if not url or url in seen:
            continue
        seen.add(url)
        remainder = stripped[url_end + 1 :].strip()
        summary = remainder[1:].strip() if remainder.startswith(":") else remainder
        summaries.append(
            ArticleSummary(id=url, title=title or url, summary=summary, url=url)
        )
    return summaries


def docs_markdown_url(article: str, docs_base: str) -> str:
    value = article.strip()
    base = docs_base.rstrip("/")
    if value.startswith("http://") or value.startswith("https://"):
        target = value
    else:
        target = base + "/" + value.lstrip("/")
    if target.endswith("/"):
        target = target[:-1]
    if not target.endswith(".md") and not target.endswith(".mdx"):
        target += ".md"
    return target


def docs_markdown_url_candidates(article: str, docs_base: str) -> list[str]:
    primary = docs_markdown_url(article, docs_base)
    stem = primary
    for suffix in (".md", ".mdx"):
        if stem.endswith(suffix):
            stem = stem[: -len(suffix)]
            break
    ordered: list[str] = []
    for candidate in (primary, stem + ".mdx", stem + ".md"):
        if candidate not in ordered:
            ordered.append(candidate)
    return ordered


def wiki_search_url(keywords: list[str], offset: int) -> str:
    query = quote_plus(" ".join(keywords))
    url = (
        WIKI_BASE
        + "index.php?title=Special:Search&fulltext=1&search="
        + query
        + "&limit="
        + str(WIKI_RESULTS_PER_PAGE)
    )
    if offset > 0:
        url += "&offset=" + str(offset)
    return url


def wiki_article_url(article: str) -> str:
    value = article.strip()
    if value.startswith("http://") or value.startswith("https://"):
        return value
    return WIKI_BASE + value.lstrip("/")


def parse_wiki_search(page_html: str) -> tuple[list[ArticleSummary], int | None, bool]:
    tree = lxml_html.fromstring(page_html)
    summaries: list[ArticleSummary] = []
    seen: set[str] = set()
    for result in tree.cssselect("li.mw-search-result"):
        heading = result.cssselect("div.mw-search-result-heading a")
        if not heading:
            continue
        anchor = heading[0]
        href = anchor.get("href", "")
        if not href:
            continue
        identifier = href.split("#", 1)[0].lstrip("/")
        if not identifier or identifier in seen:
            continue
        seen.add(identifier)
        snippet_nodes = result.cssselect("div.searchresult")
        info_nodes = result.cssselect("div.mw-search-result-data")
        metadata = {}
        if info_nodes:
            metadata["info"] = _clean(info_nodes[0])
        summaries.append(
            ArticleSummary(
                id=identifier,
                title=(anchor.get("title") or _clean(anchor)).strip(),
                summary=_clean(snippet_nodes[0]) if snippet_nodes else "",
                url=_absolute_wiki(href),
                metadata={k: v for k, v in metadata.items() if v},
            )
        )

    total = None
    for info in tree.cssselect("[data-mw-num-results-total]"):
        raw = info.get("data-mw-num-results-total")
        if raw and raw.isdigit():
            total = int(raw)
            break
    if total is None:
        for info in tree.cssselect("div.results-info, div.mw-search-results-info"):
            text = _clean(info)
            digits = "".join(ch for ch in text.split("of")[-1] if ch.isdigit())
            if digits:
                total = int(digits)
                break

    has_next = bool(tree.cssselect("a.mw-nextlink"))
    return summaries, total, has_next


def _absolute_wiki(href: str) -> str:
    if not href:
        return ""
    return urljoin(WIKI_BASE, href.lstrip("."))


_WIKI_DROP_SELECTORS = (
    ".toc",
    "#toc",
    ".docnav",
    ".navigation-not-searchable",
    ".mw-pt-languages",
    ".mw-editsection",
    ".noprint",
    ".printfooter",
    ".mw-jump-link",
    "script",
    "style",
    "table.metadata",
)
_WIKI_BLOCK_TAGS = ("h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "pre", "dt", "dd")


def parse_wiki_article(page_html: str) -> tuple[str, str]:
    tree = lxml_html.fromstring(page_html)
    title = ""
    heading = tree.cssselect("h1#firstHeading, h1.firstHeading")
    if heading:
        title = _clean(heading[0])

    roots = tree.cssselect("#mw-content-text .mw-parser-output")
    if not roots:
        roots = tree.cssselect("#mw-content-text")
    if not roots:
        return title, ""
    root = roots[0]

    for selector in _WIKI_DROP_SELECTORS:
        for node in root.cssselect(selector):
            parent = node.getparent()
            if parent is not None:
                parent.remove(node)

    block_tags = set(_WIKI_BLOCK_TAGS)
    lines: list[str] = []
    for element in root.iter():
        if element.tag not in block_tags:
            continue
        if any(ancestor.tag in block_tags for ancestor in element.iterancestors()):
            continue
        text = _clean(element)
        if not text:
            continue
        if element.tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            lines.append("## " + text)
        elif element.tag == "li":
            lines.append("- " + text)
        elif element.tag == "pre":
            lines.append("```\n" + text + "\n```")
        else:
            lines.append(text)

    return title, "\n\n".join(lines).strip()


def normalize_wiki_article(article: str) -> str:
    value = article.strip()
    if not value:
        raise HubbleError(422, "existing-freecad-docs article id is required")
    return value


WEB_SEARCH_MAX_RESULTS = 25
WEB_SEARCH_DEFAULT_RESULTS = 10
WEB_SEARCH_TEXT_CHAR_LIMIT = 4000
MAX_WEB_DOMAINS = 25


class WebSearchType(str, Enum):
    auto = "auto"
    fast = "fast"
    instant = "instant"


class WebSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    query: str = Field(min_length=1, max_length=2000)
    num_results: int = Field(
        default=WEB_SEARCH_DEFAULT_RESULTS, ge=1, le=WEB_SEARCH_MAX_RESULTS
    )
    type: WebSearchType = WebSearchType.auto
    include_domains: str = Field(default="", max_length=2000)
    exclude_domains: str = Field(default="", max_length=2000)
    include_text: bool = False
    text_char_limit: int = Field(
        default=WEB_SEARCH_TEXT_CHAR_LIMIT, ge=500, le=TRUNCATE_MAX
    )

    def _parse_domains(self, raw: str, field: str) -> list[str]:
        values = [item.strip() for item in raw.split(",") if item.strip()]
        if len(values) > MAX_WEB_DOMAINS:
            raise HubbleError(422, f"{field} accepts at most {MAX_WEB_DOMAINS} values")
        cleaned: list[str] = []
        for value in values:
            host = value.lower()
            for prefix in ("https://", "http://"):
                if host.startswith(prefix):
                    host = host[len(prefix) :]
            host = host.strip("/").strip()
            if host and host not in cleaned:
                cleaned.append(host)
        return cleaned

    def parsed_include_domains(self) -> list[str]:
        return self._parse_domains(self.include_domains, "include_domains")

    def parsed_exclude_domains(self) -> list[str]:
        return self._parse_domains(self.exclude_domains, "exclude_domains")


class WebSearchItem(BaseModel):
    title: str
    url: str
    published_date: str | None = None
    author: str | None = None
    score: float | None = None
    highlights: list[str] = Field(default_factory=list)
    text: str | None = None


class WebSearchResult(BaseModel):
    query: str
    type: str
    returned: int
    results: list[WebSearchItem] = Field(default_factory=list)


class WebFetchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    url: str = Field(min_length=1, max_length=2000)
    char_limit_overide: bool = False
    highlights_query: str | None = Field(default=None, max_length=2000)

    def parsed_url(self) -> str:
        value = self.url.strip()
        parsed = urlparse(value)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise HubbleError(
                422, "url must be an absolute http or https URL (e.g. https://...)"
            )
        return value


class WebFetchResult(BaseModel):
    url: str
    title: str
    content: str
    truncated: bool
    char_limit: int
    full_length: int
    published_date: str | None = None
    author: str | None = None
    highlights: list[str] = Field(default_factory=list)
