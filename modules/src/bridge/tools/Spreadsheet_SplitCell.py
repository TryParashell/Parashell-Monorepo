from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Spreadsheet_SplitCell(ctx: Context) -> list[TextContent]:
    """run split cell"""
    try:
        return run_toolbar_tool("Spreadsheet_SplitCell")
    except Exception as exc:
        return toolbar_failure_text("Spreadsheet_SplitCell", exc)
