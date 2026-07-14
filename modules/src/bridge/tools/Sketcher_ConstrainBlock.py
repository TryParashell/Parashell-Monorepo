from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Sketcher_ConstrainBlock(ctx: Context) -> list[TextContent]:
    """run block constraint"""
    try:
        return run_toolbar_tool("Sketcher_ConstrainBlock")
    except Exception as exc:
        return toolbar_failure_text("Sketcher_ConstrainBlock", exc)
