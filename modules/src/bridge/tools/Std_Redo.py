from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Std_Redo(ctx: Context) -> list[TextContent]:
    """run redo"""
    try:
        return run_toolbar_tool("Std_Redo")
    except Exception as exc:
        return toolbar_failure_text("Std_Redo", exc)
