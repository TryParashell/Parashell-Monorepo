import json
import urllib.error
import urllib.request

import discovery
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import logger, mcp, text_response

_SOURCES = ("parashell-docs", "existing-freecad-docs", "freecad-forum")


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


def _http_error_detail(error: urllib.error.HTTPError) -> str:
    try:
        payload = json.loads(error.read().decode("utf-8"))
    except Exception:
        payload = None
    if isinstance(payload, dict):
        detail = payload.get("detail") or payload.get("message") or payload.get("error")
        if isinstance(detail, (dict, list)):
            return json.dumps(detail, ensure_ascii=False)
        if detail:
            return str(detail)
    reason = str(getattr(error, "reason", "") or "").strip()
    return reason or "the service did not provide an error detail"


@mcp.tool()
def gather_context(
    ctx: Context,
    source: str,
    keywords: str,
    limit: int = 20,
) -> list[TextContent]:
    """search parashell and freecad documentation"""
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
        gather_url = discovery.discover_hubble_gather_url()
    except Exception as e:
        logger.error(f"Hubble endpoint resolution failed: {e}")
        return text_response(
            f"Could not resolve the context gathering service: {e}. Retry after "
            "HostControl connectivity is restored."
        )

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
            request, timeout=240, context=discovery.verifying_ssl_context()
        ) as resp:
            result = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = _http_error_detail(e)
        selected = ", ".join(parsed_sources)
        logger.error(f"Hubble returned HTTP {e.code}: {detail}")
        return text_response(
            f"Context search failed for {selected} (HTTP {e.code}): {detail}. "
            "Retry each source separately to isolate the unavailable provider; "
            "retry later if the same source remains unavailable."
        )
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        reason = str(getattr(e, "reason", e))
        logger.error(f"Hubble request failed: {reason}")
        return text_response(
            f"Context search could not reach the service: {reason}. Check the "
            "network connection and retry."
        )
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        logger.error(f"Hubble response decoding failed: {e}")
        return text_response(
            "Context search returned an invalid response. Retry once; if it "
            "persists, report the Hubble response-decoding failure."
        )

    return text_response(_format_results(result))
