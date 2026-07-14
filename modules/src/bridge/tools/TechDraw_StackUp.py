from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def TechDraw_StackUp(ctx: Context) -> list[TextContent]:
    """run stack up"""
    try:
        return run_toolbar_tool("TechDraw_StackUp")
    except Exception as exc:
        return toolbar_failure_text("TechDraw_StackUp", exc)
