from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def cam_dressup_drag_knife(ctx: Context) -> list[TextContent]:
    """run drag knife"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.cam_dressup_drag_knife()
        )
    except Exception as exc:
        return toolbar_failure_text("cam_dressup_drag_knife", exc)
