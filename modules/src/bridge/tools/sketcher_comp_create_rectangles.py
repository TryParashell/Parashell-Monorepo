from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def sketcher_comp_create_rectangles(ctx: Context) -> list[TextContent]:
    """run rectangle"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.sketcher_comp_create_rectangles()
        )
    except Exception as exc:
        return toolbar_failure_text("sketcher_comp_create_rectangles", exc)
