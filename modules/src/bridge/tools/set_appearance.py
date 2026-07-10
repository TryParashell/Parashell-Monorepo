from mcp.server.fastmcp import Context
from mcp.types import TextContent
from typing import Any
from bridge import get_parashell_connection, json_response, logger, mcp, text_response


@mcp.tool()
def set_appearance(
    ctx: Context,
    doc_name: str,
    targets: list[str],
    properties: dict[str, Any],
) -> list[TextContent]:
    """set appearance"""
    try:
        res = get_parashell_connection().set_appearance(doc_name, targets, properties)
        if not res.get("success"):
            return text_response(f"set_appearance failed: {res.get('error')}")
        return json_response(
            {
                "applied": res.get("applied", []),
                "missing": res.get("missing", []),
                "errors": res.get("errors", []),
            }
        )
    except Exception as e:
        logger.error(f"set_appearance failed: {e}")
        return text_response(f"set_appearance failed: {e}")
