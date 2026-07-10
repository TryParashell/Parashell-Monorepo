import calcinator
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import json_response, mcp


@mcp.tool()
def calc_differentiate(
    ctx: Context, expression: str, variable: str = "x", order: int = 1
) -> list[TextContent]:
    """calculate differentiate"""
    return json_response(calcinator.differentiate(expression, variable, order))
