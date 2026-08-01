from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import (
    get_parashell_connection,
    json_response,
    logger,
    mcp,
    text_response,
)


@mcp.tool()
def grep(
    ctx: Context,
    query: str,
    mode: str = "both",
    location: str = "*",
    limit: int = 50,
) -> list[TextContent]:
    """search the cad workspace with ripgrep or semgrep"""
    try:
        res = get_parashell_connection().grep(query, mode, location, limit)
        if res.get("success"):
            payload = {key: value for key, value in res.items() if key != "success"}
            return json_response(payload)
        return text_response(f"Failed to grep workspace: {res.get('error')}")
    except Exception as e:
        logger.error(f"Failed to grep workspace: {e}")
        return text_response(f"Failed to grep workspace: {e}")
