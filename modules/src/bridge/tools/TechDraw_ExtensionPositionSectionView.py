from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def TechDraw_ExtensionPositionSectionView(ctx: Context) -> list[TextContent]:
    """run position section view"""
    try:
        return run_toolbar_tool("TechDraw_ExtensionPositionSectionView")
    except Exception as exc:
        return toolbar_failure_text("TechDraw_ExtensionPositionSectionView", exc)
