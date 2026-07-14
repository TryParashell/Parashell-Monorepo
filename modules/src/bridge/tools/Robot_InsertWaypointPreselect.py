from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Robot_InsertWaypointPreselect(ctx: Context) -> list[TextContent]:
    """run insert in trajectory"""
    try:
        return run_toolbar_tool("Robot_InsertWaypointPreselect")
    except Exception as exc:
        return toolbar_failure_text("Robot_InsertWaypointPreselect", exc)
