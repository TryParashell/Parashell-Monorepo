import calcinator
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from typing import Any
from bridge import json_response, mcp


@mcp.tool()
def calc_vector(
    ctx: Context,
    operation: str,
    vector_a: list[Any],
    vector_b: Any = None,
) -> list[TextContent]:
    """calculate vector"""
    return json_response(calcinator.vector_operation(operation, vector_a, vector_b))
