import calcinator
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from typing import Any
from bridge import json_response, mcp


@mcp.tool()
def calc_series(
    ctx: Context,
    expression: str,
    variable: str = "x",
    point: Any = 0,
    order: int = 6,
) -> list[TextContent]:
    """calculate series"""
    return json_response(
        calcinator.series_expansion(expression, variable, point, order)
    )
