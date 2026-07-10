import calcinator
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from typing import Any
from bridge import json_response, mcp


@mcp.tool()
def calc_solve(ctx: Context, equations: Any, unknowns: Any = None) -> list[TextContent]:
    """calculate solve"""
    return json_response(calcinator.solve_equation(equations, unknowns))
