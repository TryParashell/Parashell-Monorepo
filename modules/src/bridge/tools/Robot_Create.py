from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Robot_Create(ctx: Context) -> list[TextContent]:
    """run place robot"""
    try:
        return run_toolbar_tool("Robot_Create")
    except Exception as exc:
        return toolbar_failure_text("Robot_Create", exc)
