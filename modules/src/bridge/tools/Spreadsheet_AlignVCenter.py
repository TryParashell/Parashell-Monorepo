from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Spreadsheet_AlignVCenter(ctx: Context) -> list[TextContent]:
    """run align vertical center"""
    try:
        return run_toolbar_tool("Spreadsheet_AlignVCenter")
    except Exception as exc:
        return toolbar_failure_text("Spreadsheet_AlignVCenter", exc)
