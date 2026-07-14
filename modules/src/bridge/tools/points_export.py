from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def points_export(ctx: Context) -> list[TextContent]:
    """run export points"""
    try:
        return toolbar_result_text(get_parashell_connection().server.points_export())
    except Exception as exc:
        return toolbar_failure_text("points_export", exc)
