import calcinator
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from typing import Any
from bridge import json_response, mcp


@mcp.tool()
def calc_limit(
    ctx: Context,
    expression: str,
    variable: str = "x",
    point: Any = "0",
    direction: str = "+",
) -> list[TextContent]:
    """calculate limit"""
    return json_response(
        calcinator.limit_expression(expression, variable, point, direction)
    )
