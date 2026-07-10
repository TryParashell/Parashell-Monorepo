import calcinator
from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import json_response, mcp


@mcp.tool()
def calc_statistics(
    ctx: Context,
    operation: str,
    data: list[float],
    data_y: list[float] | None = None,
    confidence: float = 0.95,
    popmean: float = 0.0,
) -> list[TextContent]:
    """calculate statistics"""
    return json_response(
        calcinator.statistics(operation, data, data_y, confidence, popmean)
    )
