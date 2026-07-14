from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def part_edge_selection(ctx: Context) -> list[TextContent]:
    """run edge selection"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.part_edge_selection()
        )
    except Exception as exc:
        return toolbar_failure_text("part_edge_selection", exc)
