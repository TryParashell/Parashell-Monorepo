from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Sketcher_CreateCircle(ctx: Context) -> list[TextContent]:
    """run circle from center"""
    try:
        return run_toolbar_tool("Sketcher_CreateCircle")
    except Exception as exc:
        return toolbar_failure_text("Sketcher_CreateCircle", exc)
