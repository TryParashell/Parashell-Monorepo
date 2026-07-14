from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Spreadsheet_StyleUnderline(ctx: Context) -> list[TextContent]:
    """run underline text"""
    try:
        return run_toolbar_tool("Spreadsheet_StyleUnderline")
    except Exception as exc:
        return toolbar_failure_text("Spreadsheet_StyleUnderline", exc)
