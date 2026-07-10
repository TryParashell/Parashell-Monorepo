import calcinator
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from typing import Any
from bridge import json_response, mcp


@mcp.tool()
def calc_distribution(
    ctx: Context,
    name: str,
    operation: str,
    x: Any = None,
    params: list[float] | None = None,
    q: float | None = None,
) -> list[TextContent]:
    """calculate distribution"""
    return json_response(calcinator.distribution(name, operation, x, params, q))
