from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Spreadsheet_Import(ctx: Context) -> list[TextContent]:
    """run import spreadsheet"""
    try:
        return run_toolbar_tool("Spreadsheet_Import")
    except Exception as exc:
        return toolbar_failure_text("Spreadsheet_Import", exc)
