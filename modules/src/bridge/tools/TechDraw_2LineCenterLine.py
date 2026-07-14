from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def TechDraw_2LineCenterLine(ctx: Context) -> list[TextContent]:
    """run centerline between 2 lines"""
    try:
        return run_toolbar_tool("TechDraw_2LineCenterLine")
    except Exception as exc:
        return toolbar_failure_text("TechDraw_2LineCenterLine", exc)
