from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def sketcher_create_ellipse_by_3_points(ctx: Context) -> list[TextContent]:
    """run ellipse from 3 points"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.sketcher_create_ellipse_by_3_points()
        )
    except Exception as exc:
        return toolbar_failure_text("sketcher_create_ellipse_by_3_points", exc)
