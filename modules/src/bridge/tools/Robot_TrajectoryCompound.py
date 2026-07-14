from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Robot_TrajectoryCompound(ctx: Context) -> list[TextContent]:
    """run trajectory compound"""
    try:
        return run_toolbar_tool("Robot_TrajectoryCompound")
    except Exception as exc:
        return toolbar_failure_text("Robot_TrajectoryCompound", exc)
