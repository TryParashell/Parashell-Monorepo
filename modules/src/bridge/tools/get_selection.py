from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, json_response, logger, mcp, text_response


@mcp.tool()
def get_selection(ctx: Context) -> list[TextContent]:
    """get selection"""
    try:
        return json_response(get_parashell_connection().get_selection())
    except Exception as e:
        logger.error(f"Failed to get selection: {e}")
        return text_response(f"Failed to get selection: {e}")
