from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def PartDesign_SubtractiveWedge(ctx: Context) -> list[TextContent]:
    """run subtractive wedge"""
    try:
        return run_toolbar_tool("PartDesign_SubtractiveWedge")
    except Exception as exc:
        return toolbar_failure_text("PartDesign_SubtractiveWedge", exc)
