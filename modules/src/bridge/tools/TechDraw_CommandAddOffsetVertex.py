from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def TechDraw_CommandAddOffsetVertex(ctx: Context) -> list[TextContent]:
    """run offset vertex"""
    try:
        return run_toolbar_tool("TechDraw_CommandAddOffsetVertex")
    except Exception as exc:
        return toolbar_failure_text("TechDraw_CommandAddOffsetVertex", exc)
