from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def open_scad_replace_object(ctx: Context) -> list[TextContent]:
    """run replace object"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.open_scad_replace_object()
        )
    except Exception as exc:
        return toolbar_failure_text("open_scad_replace_object", exc)
