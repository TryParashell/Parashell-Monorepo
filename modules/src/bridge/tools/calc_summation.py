import calcinator
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from typing import Any
from bridge import json_response, mcp


@mcp.tool()
def calc_summation(
    ctx: Context,
    expression: str,
    variable: str = "x",
    lower: Any = 0,
    upper: Any = 10,
) -> list[TextContent]:
    """calculate summation"""
    return json_response(calcinator.summation(expression, variable, lower, upper))
