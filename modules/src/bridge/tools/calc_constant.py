import calcinator
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import json_response, mcp


@mcp.tool()
def calc_constant(ctx: Context, name: str) -> list[TextContent]:
    """calculate constant"""
    return json_response(calcinator.constant(name))
