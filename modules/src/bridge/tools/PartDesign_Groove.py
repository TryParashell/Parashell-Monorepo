from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def PartDesign_Groove(ctx: Context) -> list[TextContent]:
    """run groove"""
    try:
        return run_toolbar_tool("PartDesign_Groove")
    except Exception as exc:
        return toolbar_failure_text("PartDesign_Groove", exc)
