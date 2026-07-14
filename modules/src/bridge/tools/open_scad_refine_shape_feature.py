from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def open_scad_refine_shape_feature(ctx: Context) -> list[TextContent]:
    """run refine shape feature"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.open_scad_refine_shape_feature()
        )
    except Exception as exc:
        return toolbar_failure_text("open_scad_refine_shape_feature", exc)
