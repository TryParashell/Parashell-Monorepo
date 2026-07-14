from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Draft_ShapeString(ctx: Context) -> list[TextContent]:
    """run shape from text"""
    try:
        return run_toolbar_tool("Draft_ShapeString")
    except Exception as exc:
        return toolbar_failure_text("Draft_ShapeString", exc)
