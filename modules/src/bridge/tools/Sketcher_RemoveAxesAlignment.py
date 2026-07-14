from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Sketcher_RemoveAxesAlignment(ctx: Context) -> list[TextContent]:
    """run remove axes alignment"""
    try:
        return run_toolbar_tool("Sketcher_RemoveAxesAlignment")
    except Exception as exc:
        return toolbar_failure_text("Sketcher_RemoveAxesAlignment", exc)
