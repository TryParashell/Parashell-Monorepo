from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Robot_Simulate(ctx: Context) -> list[TextContent]:
    """run simulate trajectory"""
    try:
        return run_toolbar_tool("Robot_Simulate")
    except Exception as exc:
        return toolbar_failure_text("Robot_Simulate", exc)
