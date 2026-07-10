import calcinator
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import json_response, mcp


@mcp.tool()
def calc_transform(
    ctx: Context, expression: str, operation: str = "simplify"
) -> list[TextContent]:
    """calculate transform"""
    return json_response(calcinator.transform_expression(expression, operation))
