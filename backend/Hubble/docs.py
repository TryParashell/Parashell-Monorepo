from __future__ import annotations

import json
import logging
import os
import ssl
from urllib.error import HTTPError, URLError
from urllib.request import Request as UrlRequest, urlopen

from core import (
    ArticleSummary,
    HubbleError,
    docs_markdown_url_candidates,
    parse_docs_index,
    rank_summaries,
)

logger = logging.getLogger("hubble.docs")

_MINTLIFY_SEARCH_BASE = "https://api.mintlify.com/discovery/v1/search/"
_MINTLIFY_MAX_PAGE_SIZE = 50
_SUMMARY_MAX_CHARS = 500
_HTTP_TIMEOUT = 20
_USER_AGENT = "PS-Hubble/0.1.0"


def docs_base() -> str:
    value = os.environ.get("HUBBLE_PARASHELL_DOCS_BASE", "").strip()
    if not value:
        raise HubbleError(500, "Docs is not configured on the server")
    return value.rstrip("/")


def _mintlify_domain() -> str:
    return os.environ.get("HUBBLE_MINTLIFY_DOMAIN", "").strip()


def _mintlify_api_key() -> str:
    return os.environ.get("HUBBLE_MINTLIFY_API_KEY", "").strip()


def _ssl_context() -> ssl.SSLContext:
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def _get(url: str) -> str:
    request = UrlRequest(
        url,
        headers={
            "Accept": "text/plain, text/markdown, */*",
            "User-Agent": _USER_AGENT,
        },
        method="GET",
    )
    try:
        with urlopen(
            request, timeout=_HTTP_TIMEOUT, context=_ssl_context()
        ) as response:
            charset = response.headers.get_content_charset() or "utf-8"
            return response.read().decode(charset, errors="replace")
    except HTTPError as exc:
        if exc.code == 404:
            raise HubbleError(404, "the requested Parashell docs page was not found")
        logger.exception("parashell docs GET failed url=%s status=%s", url, exc.code)
        raise HubbleError(
            502, "the Parashell documentation site returned an error"
        ) from exc
    except (URLError, OSError, ValueError) as exc:
        logger.exception("parashell docs GET errored url=%s", url)
        raise HubbleError(
            502, "failed to reach the Parashell documentation site"
        ) from exc


def _derive_title(path: str, metadata: dict) -> str:
    for key in ("title", "name", "heading"):
        value = metadata.get(key) if isinstance(metadata, dict) else None
        if isinstance(value, str) and value.strip():
            return value.strip()
    tail = path.rstrip("/").rsplit("/", 1)[-1]
    tail = tail.split("?", 1)[0].split("#", 1)[0]
    for suffix in (".md", ".mdx"):
        if tail.endswith(suffix):
            tail = tail[: -len(suffix)]
    tail = tail.replace("-", " ").replace("_", " ").strip()
    return tail.title() if tail else path


def _search_via_api(keywords: list[str], limit: int) -> list[ArticleSummary]:
    domain = _mintlify_domain()
    api_key = _mintlify_api_key()
    body = json.dumps(
        {
            "query": " ".join(keywords),
            "pageSize": max(1, min(limit, _MINTLIFY_MAX_PAGE_SIZE)),
        }
    ).encode("utf-8")
    request = UrlRequest(
        _MINTLIFY_SEARCH_BASE + domain,
        data=body,
        headers={
            "Authorization": "Bearer " + api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": _USER_AGENT,
        },
        method="POST",
    )
    try:
        with urlopen(
            request, timeout=_HTTP_TIMEOUT, context=_ssl_context()
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code in (401, 403):
            logger.exception(
                "parashell docs search unauthorized domain=%s status=%s",
                domain,
                exc.code,
            )
            raise HubbleError(
                502, "not authorized to query the Parashell documentation"
            ) from exc
        logger.exception(
            "parashell docs search failed domain=%s status=%s", domain, exc.code
        )
        raise HubbleError(
            502, "the Parashell documentation search returned an error"
        ) from exc
    except (URLError, OSError, ValueError) as exc:
        logger.exception("parashell docs search errored domain=%s", domain)
        raise HubbleError(
            502, "failed to reach the Parashell documentation search"
        ) from exc

    if not isinstance(payload, list):
        raise HubbleError(502, "the Parashell documentation search was malformed")

    summaries: list[ArticleSummary] = []
    seen: set[str] = set()
    for item in payload:
        if not isinstance(item, dict):
            continue
        path = item.get("path")
        if not isinstance(path, str) or not path.strip():
            continue
        path = path.strip()
        if path in seen:
            continue
        seen.add(path)
        metadata = item.get("metadata")
        metadata = metadata if isinstance(metadata, dict) else {}
        content = item.get("content")
        summary = content.strip() if isinstance(content, str) else ""
        if len(summary) > _SUMMARY_MAX_CHARS:
            summary = summary[:_SUMMARY_MAX_CHARS].rstrip() + "…"
        summaries.append(
            ArticleSummary(
                id=path,
                title=_derive_title(path, metadata),
                summary=summary,
                url=path,
            )
        )
    return summaries[:limit]


def _search_via_index(keywords: list[str], limit: int) -> list[ArticleSummary]:
    index_text = _get(docs_base() + "/llms.txt")
    summaries = parse_docs_index(index_text)
    if not summaries:
        raise HubbleError(502, "the Parashell documentation index was empty")
    return rank_summaries(summaries, keywords, limit)


def search_docs(keywords: list[str], limit: int) -> list[ArticleSummary]:
    if _mintlify_domain() and _mintlify_api_key():
        return _search_via_api(keywords, limit)
    return _search_via_index(keywords, limit)


def fetch_doc(article: str) -> tuple[str, str, str]:
    candidates = docs_markdown_url_candidates(article, docs_base())
    content: str | None = None
    url = candidates[0]
    not_found: HubbleError | None = None
    for candidate in candidates:
        try:
            content = _get(candidate)
            url = candidate
            break
        except HubbleError as exc:
            if exc.status_code == 404:
                not_found = exc
                continue
            raise
    if content is None:
        raise not_found or HubbleError(
            404, "the requested Parashell docs page was not found"
        )
    title = ""
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            title = stripped[2:].strip()
            break
    return title or article, url, content
