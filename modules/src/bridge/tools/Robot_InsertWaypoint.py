from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Robot_InsertWaypoint(ctx: Context) -> list[TextContent]:
    """run insert in trajectory"""
    try:
        return run_toolbar_tool("Robot_InsertWaypoint")
    except Exception as exc:
        return toolbar_failure_text("Robot_InsertWaypoint", exc)
