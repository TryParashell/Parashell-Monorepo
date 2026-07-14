import json
import os
import urllib.error
import urllib.request

import discovery
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import logger, mcp, text_response

_TYPES = ("auto", "fast", "instant")
_MAX_RESULTS = 25


def _search_url() -> str:
    override = os.environ.get("PARASHELL_HUBBLE_SEARCH_URL", "").strip()
    if override:
        return override
    return discovery.discover_hubble_search_url()


def _workos_access_token() -> str | None:
    try:
        import auth_core

        return auth_core.valid_access_token()
    except Exception:
        return None


def _format_results(payload: dict) -> str:
    results = payload.get("results") or []
    query = payload.get("query", "")
    returned = payload.get("returned", len(results))
    lines = [f"Web search results for: {query} ({returned} shown)", ""]
    if not results:
        lines.append("No results were found. Try broader or different keywords.")
        return "\n".join(lines).strip()
    for index, item in enumerate(results, start=1):
        title = (item.get("title") or "").strip() or "(untitled)"
        url = (item.get("url") or "").strip()
        lines.append(f"{index}. {title}")
        lines.append(f"   url: {url}")
        published = (item.get("published_date") or "").strip()
        author = (item.get("author") or "").strip()
        meta = []
        if author:
            meta.append(f"author={author}")
        if published:
            meta.append(f"published={published}")
        if meta:
            lines.append("   " + ", ".join(meta))
        for highlight in item.get("highlights") or []:
            snippet = " ".join(str(highlight).split())
            if snippet:
                lines.append(f"   > {snippet}")
        text = (item.get("text") or "").strip()
        if text:
            lines.append(f"   text: {text}")
        lines.append("")
    lines.append("Use web_fetch with a url above to read the full page text.")
    return "\n".join(lines).strip()


@mcp.tool()
def web_search(
    ctx: Context,
    query: str,
    num_results: int = 10,
    type: str = "auto",
    include_domains: str = "",
    exclude_domains: str = "",
    include_text: bool = False,
) -> list[TextContent]:
    """Search the live web for current, external information and get ranked results with relevant highlight snippets. Use this for anything outside Parashell/FreeCAD docs and the forum (which are covered by gather_context): current events, library or standard references, vendor specs, pricing, general research, or verifying a fact you are unsure about.

    'query' is a natural-language search. 'num_results' (1-25, default 10) caps how many results come back. 'type' is one of auto (balanced, default), fast (lower latency), or instant (fastest, for quick lookups). 'include_domains' and 'exclude_domains' are optional comma-separated domain lists (e.g. 'arxiv.org,github.com') to restrict or filter sources. Set 'include_text' true to also pull a short text excerpt per result; leave it false to keep results compact and use web_fetch on a chosen url for the full page.
    """
    parsed_query = query.strip()
    if not parsed_query:
        return text_response("Provide a search query.")
    if num_results < 1 or num_results > _MAX_RESULTS:
        return text_response(f"num_results must be between 1 and {_MAX_RESULTS}.")
    parsed_type = type.strip().lower()
    if parsed_type not in _TYPES:
        return text_response(
            "Unknown type '" + type + "'. Allowed: " + ", ".join(_TYPES) + "."
        )

    token = _workos_access_token()
    if not token:
        return text_response(
            "Cannot search the web: no signed-in Parashell user was found. Ask the "
            "user to sign in, then try again."
        )

    try:
        search_url = _search_url()
    except Exception as e:
        logger.error(f"Hubble endpoint resolution failed: {e}")
        return text_response("Could not reach the web search service.")

    body = {
        "query": parsed_query,
        "num_results": int(num_results),
        "type": parsed_type,
        "include_domains": include_domains.strip(),
        "exclude_domains": exclude_domains.strip(),
        "include_text": bool(include_text),
    }
    request = urllib.request.Request(
        search_url,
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
        return text_response(f"Failed to search the web (HTTP {e.code}){suffix}")
    except Exception as e:
        logger.error(f"Hubble request failed: {e}")
        return text_response("Failed to search the web: the service is unreachable.")

    return text_response(_format_results(result))
