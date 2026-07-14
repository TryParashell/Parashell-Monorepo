from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def robot_restore_home_pos(ctx: Context) -> list[TextContent]:
    """run move to home"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.robot_restore_home_pos()
        )
    except Exception as exc:
        return toolbar_failure_text("robot_restore_home_pos", exc)
