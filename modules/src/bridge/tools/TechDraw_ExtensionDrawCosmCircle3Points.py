from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def TechDraw_ExtensionDrawCosmCircle3Points(ctx: Context) -> list[TextContent]:
    """run cosmetic 3 point circle"""
    try:
        return run_toolbar_tool("TechDraw_ExtensionDrawCosmCircle3Points")
    except Exception as exc:
        return toolbar_failure_text("TechDraw_ExtensionDrawCosmCircle3Points", exc)
