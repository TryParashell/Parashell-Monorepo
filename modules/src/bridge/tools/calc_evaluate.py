import calcinator
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from typing import Any
from bridge import json_response, mcp


@mcp.tool()
def calc_evaluate(
    ctx: Context, expression: str, variables: dict[str, Any] | None = None
) -> list[TextContent]:
    """calculate evaluate"""
    return json_response(calcinator.evaluate(expression, variables))
