import json
import os
import urllib.error
import urllib.request

import discovery
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import logger, mcp, text_response

_SOURCES = ("parashell-docs", "existing-freecad-docs", "freecad-forum")


def _gather_url() -> str:
    override = os.environ.get("PARASHELL_HUBBLE_GATHER_URL", "").strip()
    if override:
        return override
    return discovery.discover_hubble_gather_url()


def _workos_access_token() -> str | None:
    try:
        import auth_core

        return auth_core.valid_access_token()
    except Exception:
        return None


def _format_results(payload: dict) -> str:
    keywords = ", ".join(payload.get("keywords", []))
    lines = [f"Context for keywords: {keywords}", ""]
    for entry in payload.get("results", []):
        source = entry.get("source", "unknown")
        if not entry.get("available", False):
            message = entry.get("message") or "source unavailable"
            lines.append(f"## {source} (unavailable)")
            lines.append(message)
            lines.append("")
            continue
        total = entry.get("total_found")
        returned = entry.get("returned", 0)
        header = f"## {source} ({returned} shown"
        if total is not None:
            header += f" of {total} found"
        header += ")"
        lines.append(header)
        for item in entry.get("items", []):
            lines.append(f"- id: {item.get('id')}")
            lines.append(f"  title: {item.get('title')}")
            summary = (item.get("summary") or "").strip()
            if summary:
                lines.append(f"  summary: {summary}")
            metadata = item.get("metadata") or {}
            if metadata:
                meta = ", ".join(f"{k}={v}" for k, v in metadata.items())
                lines.append(f"  meta: {meta}")
        lines.append("")
    lines.append(
        "Use get_article with the source and an id above to read the full text."
    )
    return "\n".join(lines).strip()


@mcp.tool()
def gather_context(
    ctx: Context,
    source: str,
    keywords: str,
    limit: int = 20,
) -> list[TextContent]:
    """USE THIS WHENEVER YOU ARE ANY BIT UNSURE ABOUT ANY FREECAD-COMPATIBLE API, OR WHEN A FREECAD/PARASHELL API CALL FAILS AND YOU NEED TO TRY AGAIN. Do not guess at APIs. This searches real Parashell documentation, the official FreeCAD wiki, and the FreeCAD community forum so you can ground your next attempt in verified information.

    Provide 'source' as a comma-separated list (1-25 values) of any of: parashell-docs (the Parashell documentation), existing-freecad-docs (the official FreeCAD wiki), freecad-forum (the FreeCAD community forum). 'keywords' is a comma-separated list of search terms (for example the failing class, method, or error text). 'limit' (1-100, default 20) caps results per source. Returns ranked article/post summaries with ids; pass an id to get_article for the full text.
    """
    parsed_sources = [item.strip() for item in source.split(",") if item.strip()]
    if not parsed_sources:
        return text_response("Provide at least one source.")
    if len(parsed_sources) > 25:
        return text_response("Provide at most 25 sources.")
    for value in parsed_sources:
        if value not in _SOURCES:
            return text_response(
                "Unknown source '" + value + "'. Allowed: " + ", ".join(_SOURCES) + "."
            )

    parsed_keywords = [item.strip() for item in keywords.split(",") if item.strip()]
    if not parsed_keywords:
        return text_response("Provide at least one keyword.")
    if len(parsed_keywords) > 25:
        return text_response("Provide at most 25 keywords.")

    if limit < 1 or limit > 100:
        return text_response("limit must be between 1 and 100.")

    token = _workos_access_token()
    if not token:
        return text_response(
            "Cannot gather context: no signed-in Parashell user was found. Ask the "
            "user to sign in, then try again."
        )

    try:
        gather_url = _gather_url()
    except Exception as e:
        logger.error(f"Hubble endpoint resolution failed: {e}")
        return text_response("Could not reach the context gathering service.")

    body = {
        "source": ",".join(parsed_sources),
        "keywords": ",".join(parsed_keywords),
        "limit": int(limit),
    }
    request = urllib.request.Request(
        gather_url,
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
        return text_response(f"Failed to gather context (HTTP {e.code}){suffix}")
    except Exception as e:
        logger.error(f"Hubble request failed: {e}")
        return text_response("Failed to gather context: the service is unreachable.")

    return text_response(_format_results(result))
