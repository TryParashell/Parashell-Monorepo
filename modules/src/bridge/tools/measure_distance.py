from typing import Any

from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, json_response, logger, mcp, text_response


@mcp.tool()
def measure_distance(
    ctx: Context,
    doc_name: str,
    a: Any,
    b: Any,
) -> list[TextContent]:
    """measure distance"""
    try:
        res = get_parashell_connection().measure_distance(doc_name, a, b)
        if not res.get("success"):
            return text_response(f"measure_distance failed: {res.get('error')}")
        return json_response({k: v for k, v in res.items() if k != "success"})
    except Exception as e:
        logger.error(f"measure_distance failed: {e}")
        return text_response(f"measure_distance failed: {e}")
