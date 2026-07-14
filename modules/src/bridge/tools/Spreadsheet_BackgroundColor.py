from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Spreadsheet_BackgroundColor(
    ctx: Context,
    color: list[float] | None = None,
    clear: bool = False,
) -> list[TextContent]:
    """set spreadsheet background color"""
    try:
        return run_toolbar_tool("Spreadsheet_BackgroundColor", color, clear)
    except Exception as exc:
        return toolbar_failure_text("Spreadsheet_BackgroundColor", exc)
