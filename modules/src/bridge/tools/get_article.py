import json
import os
import urllib.error
import urllib.request

import discovery
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import logger, mcp, text_response

_SOURCES = ("parashell-docs", "existing-freecad-docs", "freecad-forum")


def _article_url() -> str:
    override = os.environ.get("PARASHELL_HUBBLE_ARTICLE_URL", "").strip()
    if override:
        return override
    return discovery.discover_hubble_article_url()


def _workos_access_token() -> str | None:
    try:
        import auth_core

        return auth_core.valid_access_token()
    except Exception:
        return None


def _format_article(payload: dict) -> str:
    if not payload.get("available", True):
        message = payload.get("message") or "This source is unavailable."
        return message

    lines = []
    title = payload.get("title") or payload.get("article")
    lines.append(f"# {title}")
    url = payload.get("url")
    if url:
        lines.append(f"Source: {url}")
    pagination = payload.get("pagination")
    if isinstance(pagination, dict):
        total = pagination.get("total_posts")
        page = pagination.get("page")
        returned = pagination.get("returned")
        summary = f"Page {page}, {returned} post(s)"
        if total is not None:
            summary += f", {total} total"
        if pagination.get("has_next"):
            summary += f"; more available (request page {pagination.get('next_page')})"
        lines.append(summary)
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
    lines.append("")
    lines.append(payload.get("content", ""))
    return "\n".join(lines).strip()


@mcp.tool()
def get_article(
    ctx: Context,
    source: str,
    article: str,
    char_limit_overide: bool = False,
    limit: int = 20,
    page: int = 1,
) -> list[TextContent]:
    """READ THE FULL TEXT of an article or forum topic returned by gather_context. USE THIS TO CONFIRM A FREECAD-COMPATIBLE API BEFORE YOU RELY ON IT, especially after a failed call or when you are unsure. IT IS MANDATORY, I REPEAT MANDATORY THAT YOU DO NOT GUESS.

    'source' is one of: parashell-docs, existing-freecad-docs (the official FreeCAD wiki), freecad-forum. 'article' is an id from gather_context (for freecad-forum a topic id like 'topic:96658' or '96658', or a post id like 'post:824079'; for parashell-docs the article id/path; for existing-freecad-docs the wiki page id/title). Content is truncated to 8096 characters unless 'char_limit_overide' is true, which raises the cap to 200000. The response always reports the full character count of the document, so check that total before pulling the whole thing. For freecad-forum, 'page' (default 1) paginates the topic and 'limit' (1-100, default 20) caps the posts returned per page.
    """
    parsed_source = source.strip()
    if parsed_source not in _SOURCES:
        return text_response(
            "Unknown source '"
            + parsed_source
            + "'. Allowed: "
            + ", ".join(_SOURCES)
            + "."
        )
    if not article.strip():
        return text_response("Provide an article id.")
    if limit < 1 or limit > 100:
        return text_response("limit must be between 1 and 100.")
    if page < 1:
        return text_response("page must be 1 or greater.")

    token = _workos_access_token()
    if not token:
        return text_response(
            "Cannot fetch the article: no signed-in Parashell user was found. Ask the "
            "user to sign in, then try again."
        )

    try:
        article_url = _article_url()
    except Exception as e:
        logger.error(f"Hubble endpoint resolution failed: {e}")
        return text_response("Could not reach the context gathering service.")

    body = {
        "source": parsed_source,
        "article": article.strip(),
        "char_limit_overide": bool(char_limit_overide),
        "limit": int(limit),
        "page": int(page),
    }
    request = urllib.request.Request(
        article_url,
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
        return text_response(f"Failed to fetch the article (HTTP {e.code}){suffix}")
    except Exception as e:
        logger.error(f"Hubble request failed: {e}")
        return text_response("Failed to fetch the article: the service is unreachable.")

    return text_response(_format_article(result))
