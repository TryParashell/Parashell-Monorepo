from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Part_Tube(ctx: Context) -> list[TextContent]:
    """run tube"""
    try:
        return run_toolbar_tool("Part_Tube")
    except Exception as exc:
        return toolbar_failure_text("Part_Tube", exc)
