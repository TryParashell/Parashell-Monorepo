from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def sketcher_comp_b_spline_show_hide_geometry_information(
    ctx: Context,
) -> list[TextContent]:
    """run toggle b spline information layer"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.sketcher_comp_b_spline_show_hide_geometry_information()
        )
    except Exception as exc:
        return toolbar_failure_text(
            "sketcher_comp_b_spline_show_hide_geometry_information", exc
        )
