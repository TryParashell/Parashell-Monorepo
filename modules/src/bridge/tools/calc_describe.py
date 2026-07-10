import calcinator
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import json_response, mcp


@mcp.tool()
def calc_describe(ctx: Context, name: str) -> list[TextContent]:
    """calculate describe"""
    return json_response(calcinator.describe(name))
