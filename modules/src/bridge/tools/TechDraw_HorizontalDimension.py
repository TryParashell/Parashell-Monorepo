from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def TechDraw_HorizontalDimension(ctx: Context) -> list[TextContent]:
    """run horizontal length dimension"""
    try:
        return run_toolbar_tool("TechDraw_HorizontalDimension")
    except Exception as exc:
        return toolbar_failure_text("TechDraw_HorizontalDimension", exc)
