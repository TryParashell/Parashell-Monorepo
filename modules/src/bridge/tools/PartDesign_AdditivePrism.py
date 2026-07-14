from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def PartDesign_AdditivePrism(ctx: Context) -> list[TextContent]:
    """run additive prism"""
    try:
        return run_toolbar_tool("PartDesign_AdditivePrism")
    except Exception as exc:
        return toolbar_failure_text("PartDesign_AdditivePrism", exc)
