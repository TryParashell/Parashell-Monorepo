from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Std_DlgMacroRecord(ctx: Context) -> list[TextContent]:
    """run record macro"""
    try:
        return run_toolbar_tool("Std_DlgMacroRecord")
    except Exception as exc:
        return toolbar_failure_text("Std_DlgMacroRecord", exc)
