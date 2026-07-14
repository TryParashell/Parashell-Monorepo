from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def fem_element_geometry_2d(ctx: Context) -> list[TextContent]:
    """run shell plate thickness"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.fem_element_geometry_2d()
        )
    except Exception as exc:
        return toolbar_failure_text("fem_element_geometry_2d", exc)
