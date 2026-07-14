from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def robot_trajectory_compound(ctx: Context) -> list[TextContent]:
    """run trajectory compound"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.robot_trajectory_compound()
        )
    except Exception as exc:
        return toolbar_failure_text("robot_trajectory_compound", exc)
