import calcinator
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from typing import Any
from bridge import json_response, mcp


@mcp.tool()
def calc_integrate(
    ctx: Context,
    expression: str,
    variable: str = "x",
    lower: Any = None,
    upper: Any = None,
) -> list[TextContent]:
    """calculate integrate"""
    return json_response(
        calcinator.integrate_expression(expression, variable, lower, upper)
    )
