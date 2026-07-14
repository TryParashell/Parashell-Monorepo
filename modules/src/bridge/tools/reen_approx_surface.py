from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def reen_approx_surface(ctx: Context) -> list[TextContent]:
    """run approximate b spline surface"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.reen_approx_surface()
        )
    except Exception as exc:
        return toolbar_failure_text("reen_approx_surface", exc)
