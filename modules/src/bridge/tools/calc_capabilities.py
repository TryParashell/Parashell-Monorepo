import calcinator
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import json_response, mcp


@mcp.tool()
def calc_capabilities(ctx: Context) -> list[TextContent]:
    """calculate capabilities"""
    return json_response(calcinator.capabilities())
