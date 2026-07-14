from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def cam_rotary_surface(ctx: Context) -> list[TextContent]:
    """run rotary surface"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.cam_rotary_surface()
        )
    except Exception as exc:
        return toolbar_failure_text("cam_rotary_surface", exc)
