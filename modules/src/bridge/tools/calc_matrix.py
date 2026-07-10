import calcinator
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from typing import Any
from bridge import json_response, mcp


@mcp.tool()
def calc_matrix(
    ctx: Context,
    operation: str,
    matrix: list[list[Any]],
    matrix_b: list[list[Any]] | None = None,
    vector: list[Any] | None = None,
) -> list[TextContent]:
    """calculate matrix"""
    return json_response(
        calcinator.matrix_operation(operation, matrix, matrix_b, vector)
    )
