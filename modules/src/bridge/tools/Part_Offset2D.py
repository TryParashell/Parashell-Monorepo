from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Part_Offset2D(ctx: Context) -> list[TextContent]:
    """run 2d offset"""
    try:
        return run_toolbar_tool("Part_Offset2D")
    except Exception as exc:
        return toolbar_failure_text("Part_Offset2D", exc)
