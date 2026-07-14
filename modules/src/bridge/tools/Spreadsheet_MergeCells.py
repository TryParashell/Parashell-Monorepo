from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Spreadsheet_MergeCells(ctx: Context) -> list[TextContent]:
    """run merge cells"""
    try:
        return run_toolbar_tool("Spreadsheet_MergeCells")
    except Exception as exc:
        return toolbar_failure_text("Spreadsheet_MergeCells", exc)
