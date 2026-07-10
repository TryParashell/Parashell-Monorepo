import calcinator
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from typing import Any
from bridge import json_response, mcp


@mcp.tool()
def calc_product(
    ctx: Context,
    expression: str,
    variable: str = "x",
    lower: Any = 1,
    upper: Any = 10,
) -> list[TextContent]:
    """calculate product"""
    return json_response(
        calcinator.product_sequence(expression, variable, lower, upper)
    )
