from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def TechDraw_ExtensionCreateVertCoordDimension(ctx: Context) -> list[TextContent]:
    """run vertical coordinate dimension"""
    try:
        return run_toolbar_tool("TechDraw_ExtensionCreateVertCoordDimension")
    except Exception as exc:
        return toolbar_failure_text("TechDraw_ExtensionCreateVertCoordDimension", exc)
