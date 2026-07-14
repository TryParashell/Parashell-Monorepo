from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def tech_draw_extension_create_horiz_chamfer_dimension(
    ctx: Context,
) -> list[TextContent]:
    """run horizontal chamfer dimension"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.tech_draw_extension_create_horiz_chamfer_dimension()
        )
    except Exception as exc:
        return toolbar_failure_text(
            "tech_draw_extension_create_horiz_chamfer_dimension", exc
        )
