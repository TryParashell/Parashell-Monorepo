from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def TechDraw_ActiveView(ctx: Context) -> list[TextContent]:
    """run active view"""
    try:
        return run_toolbar_tool("TechDraw_ActiveView")
    except Exception as exc:
        return toolbar_failure_text("TechDraw_ActiveView", exc)
