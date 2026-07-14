from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def cam_select_loop(ctx: Context) -> list[TextContent]:
    """run finish selecting loop"""
    try:
        return toolbar_result_text(get_parashell_connection().server.cam_select_loop())
    except Exception as exc:
        return toolbar_failure_text("cam_select_loop", exc)
