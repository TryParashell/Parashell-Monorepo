from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def cam_pocket_3d(ctx: Context) -> list[TextContent]:
    """run 3d pocket"""
    try:
        return toolbar_result_text(get_parashell_connection().server.cam_pocket_3d())
    except Exception as exc:
        return toolbar_failure_text("cam_pocket_3d", exc)
