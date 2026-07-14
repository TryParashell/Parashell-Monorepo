from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def BIM_Create2DViews(ctx: Context) -> list[TextContent]:
    """run create 2d views"""
    try:
        return run_toolbar_tool("BIM_Create2DViews")
    except Exception as exc:
        return toolbar_failure_text("BIM_Create2DViews", exc)
