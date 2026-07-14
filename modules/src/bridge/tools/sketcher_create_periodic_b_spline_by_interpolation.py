from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def sketcher_create_periodic_b_spline_by_interpolation(
    ctx: Context,
) -> list[TextContent]:
    """run periodic b spline from knots"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.sketcher_create_periodic_b_spline_by_interpolation()
        )
    except Exception as exc:
        return toolbar_failure_text(
            "sketcher_create_periodic_b_spline_by_interpolation", exc
        )
