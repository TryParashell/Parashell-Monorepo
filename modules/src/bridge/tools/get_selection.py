from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, json_response, mcp


@mcp.tool()
def get_selection(ctx: Context) -> list[TextContent]:
    """get selection"""
    return json_response(get_parashell_connection().get_selection())
