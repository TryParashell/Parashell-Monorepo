import json
import os
import urllib.error
import urllib.request

import discovery
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import logger, mcp, text_response


def _fetch_url() -> str:
    override = os.environ.get("PARASHELL_HUBBLE_FETCH_URL", "").strip()
    if override:
        return override
    return discovery.discover_hubble_fetch_url()


def _workos_access_token() -> str | None:
    try:
        import auth_core

        return auth_core.valid_access_token()
    except Exception:
        return None


def _format_page(payload: dict) -> str:
    lines = []
    title = (payload.get("title") or "").strip() or "(untitled)"
    lines.append(f"# {title}")
    url = (payload.get("url") or "").strip()
    if url:
        lines.append(f"Source: {url}")
    published = (payload.get("published_date") or "").strip()
    author = (payload.get("author") or "").strip()
    meta = []
    if author:
        meta.append(f"author={author}")
    if published:
        meta.append(f"published={published}")
    if meta:
        lines.append(", ".join(meta))
    full_length = payload.get("full_length")
    if payload.get("truncated"):
        shown = payload.get("char_limit")
        remaining = (full_length or 0) - (shown or 0)
        lines.append(
            f"Length: {full_length} characters total; showing {shown} "
            f"({remaining} not shown). Set char_limit_overide=true to pull up to "
            f"200000 characters — weigh the total above before pulling the whole thing."
        )
    elif full_length is not None:
        lines.append(f"Length: {full_length} characters (complete, not truncated).")
    highlights = payload.get("highlights") or []
    if highlights:
        lines.append("")
        lines.append("Relevant highlights:")
        for highlight in highlights:
            snippet = " ".join(str(highlight).split())
            if snippet:
                lines.append(f"> {snippet}")
    lines.append("")
    lines.append(payload.get("content", ""))
    return "\n".join(lines).strip()


@mcp.tool()
def web_fetch(
    ctx: Context,
    url: str,
    char_limit_overide: bool = False,
    highlights_query: str = "",
) -> list[TextContent]:
    """Read the full, cleaned text of a specific web page by URL. Use this after web_search to open a result, or on any absolute http/https URL the user gives you, to ground your next step in the actual page content instead of guessing.

    'url' must be an absolute http or https URL. Content is truncated to 8096 characters unless 'char_limit_overide' is true, which raises the cap to 200000; the response always reports the full character count so you can judge whether to pull the whole thing. 'highlights_query' is optional — provide a question or phrase to also surface the most relevant excerpts from the page for that query.
    """
    parsed_url = url.strip()
    if not parsed_url:
        return text_response("Provide a url to fetch.")
    lowered = parsed_url.lower()
    if not (lowered.startswith("http://") or lowered.startswith("https://")):
        return text_response(
            "url must be an absolute http or https URL (e.g. https://...)."
        )

    token = _workos_access_token()
    if not token:
        return text_response(
            "Cannot fetch the page: no signed-in Parashell user was found. Ask the "
            "user to sign in, then try again."
        )

    try:
        fetch_url = _fetch_url()
    except Exception as e:
        logger.error(f"Hubble endpoint resolution failed: {e}")
        return text_response("Could not reach the web fetch service.")

    body = {
        "url": parsed_url,
        "char_limit_overide": bool(char_limit_overide),
        "highlights_query": highlights_query.strip() or None,
    }
    request = urllib.request.Request(
        fetch_url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": "Bearer " + token,
            "User-Agent": discovery.BRIDGE_USER_AGENT,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(
            request, timeout=120, context=discovery.verifying_ssl_context()
        ) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            error_body = json.loads(e.read().decode("utf-8"))
            detail = error_body.get("detail") if isinstance(error_body, dict) else ""
        except Exception:
            detail = ""
        logger.error(f"Hubble returned HTTP {e.code}: {e.reason}")
        suffix = f": {detail}" if detail else ""
        return text_response(f"Failed to fetch the page (HTTP {e.code}){suffix}")
    except Exception as e:
        logger.error(f"Hubble request failed: {e}")
        return text_response("Failed to fetch the page: the service is unreachable.")

    return text_response(_format_page(result))
