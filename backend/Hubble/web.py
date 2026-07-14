from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request as UrlRequest, urlopen

from core import (
    HubbleError,
    TRUNCATE_MAX,
    WebFetchRequest,
    WebFetchResult,
    WebSearchItem,
    WebSearchRequest,
    WebSearchResult,
    truncate_text,
)

_DEFAULT_EXA_BASE = "https://api.exa.ai"
_EXA_USER_AGENT = "PS-Hubble/0.1.0"
_REQUEST_TIMEOUT_SECONDS = 60


def _exa_base() -> str:
    base = (os.environ.get("HUBBLE_EXA_BASE", "") or "").strip()
    return (base or _DEFAULT_EXA_BASE).rstrip("/")


def _exa_api_key() -> str:
    key = (os.environ.get("EXA_API_KEY", "") or "").strip()
    if not key:
        raise HubbleError(503, "web search is not configured: EXA_API_KEY is unset")
    return key


def _post_exa(path: str, body: dict) -> dict:
    request = UrlRequest(
        _exa_base() + path,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": _EXA_USER_AGENT,
            "x-api-key": _exa_api_key(),
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=_REQUEST_TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = ""
        try:
            error_body = json.loads(exc.read().decode("utf-8"))
            if isinstance(error_body, dict):
                detail = str(
                    error_body.get("error")
                    or error_body.get("message")
                    or error_body.get("detail")
                    or ""
                )
        except (ValueError, OSError):
            detail = ""
        if exc.code in (401, 403):
            raise HubbleError(502, "web provider rejected the request") from exc
        if exc.code == 429:
            raise HubbleError(
                429, "web provider rate limit reached; try again shortly"
            ) from exc
        suffix = f": {detail}" if detail else ""
        raise HubbleError(
            502, f"web provider returned an error (HTTP {exc.code}){suffix}"
        ) from exc
    except (URLError, OSError) as exc:
        raise HubbleError(502, "web provider is unreachable") from exc
    except ValueError as exc:
        raise HubbleError(502, "web provider returned an unreadable response") from exc

    if not isinstance(payload, dict):
        raise HubbleError(502, "web provider returned an unexpected response")
    return payload


def _clean_str(value: object) -> str:
    if isinstance(value, str):
        return value.strip()
    if value is None:
        return ""
    return str(value)


def _clean_highlights(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    highlights: list[str] = []
    for item in value:
        text = _clean_str(item)
        if text:
            highlights.append(text)
    return highlights


def _score(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def search(payload: WebSearchRequest) -> WebSearchResult:
    body: dict = {
        "query": payload.query.strip(),
        "type": payload.type.value,
        "numResults": payload.num_results,
        "contents": {"highlights": True},
    }
    if payload.include_text:
        body["contents"]["text"] = {"maxCharacters": payload.text_char_limit}
    include_domains = payload.parsed_include_domains()
    if include_domains:
        body["includeDomains"] = include_domains
    exclude_domains = payload.parsed_exclude_domains()
    if exclude_domains:
        body["excludeDomains"] = exclude_domains

    raw = _post_exa("/search", body)
    results_raw = raw.get("results")
    items: list[WebSearchItem] = []
    if isinstance(results_raw, list):
        for entry in results_raw:
            if not isinstance(entry, dict):
                continue
            url = _clean_str(entry.get("url"))
            if not url:
                continue
            text_value = _clean_str(entry.get("text")) if payload.include_text else ""
            items.append(
                WebSearchItem(
                    title=_clean_str(entry.get("title")) or url,
                    url=url,
                    published_date=_clean_str(entry.get("publishedDate")) or None,
                    author=_clean_str(entry.get("author")) or None,
                    score=_score(entry.get("score")),
                    highlights=_clean_highlights(entry.get("highlights")),
                    text=text_value or None,
                )
            )
    return WebSearchResult(
        query=payload.query.strip(),
        type=payload.type.value,
        returned=len(items),
        results=items,
    )


def fetch(payload: WebFetchRequest) -> WebFetchResult:
    url = payload.parsed_url()
    body: dict = {
        "urls": [url],
        "text": {"maxCharacters": TRUNCATE_MAX},
    }
    highlights_query = (payload.highlights_query or "").strip()
    if highlights_query:
        body["highlights"] = {"query": highlights_query}

    raw = _post_exa("/contents", body)
    results_raw = raw.get("results")
    entry = None
    if isinstance(results_raw, list):
        for candidate in results_raw:
            if isinstance(candidate, dict) and _clean_str(candidate.get("url")):
                entry = candidate
                break

    if entry is None:
        message = _status_message(raw.get("statuses"), url)
        raise HubbleError(502, message)

    raw_text = _clean_str(entry.get("text"))
    if not raw_text:
        raise HubbleError(502, "the page returned no readable text content")

    content, truncated, char_limit, full_length = truncate_text(
        raw_text, payload.char_limit_overide
    )
    return WebFetchResult(
        url=_clean_str(entry.get("url")) or url,
        title=_clean_str(entry.get("title")) or url,
        content=content,
        truncated=truncated,
        char_limit=char_limit,
        full_length=full_length,
        published_date=_clean_str(entry.get("publishedDate")) or None,
        author=_clean_str(entry.get("author")) or None,
        highlights=_clean_highlights(entry.get("highlights")),
    )


def _status_message(statuses: object, url: str) -> str:
    if isinstance(statuses, list):
        for status in statuses:
            if not isinstance(status, dict):
                continue
            error = status.get("error")
            if isinstance(error, dict):
                tag = _clean_str(error.get("tag"))
                if tag:
                    return f"the page could not be fetched ({tag})"
            state = _clean_str(status.get("status"))
            if state and state.lower() != "success":
                return f"the page could not be fetched ({state})"
    return "the page could not be fetched"
