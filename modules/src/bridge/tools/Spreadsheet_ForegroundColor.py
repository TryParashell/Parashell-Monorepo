from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Spreadsheet_ForegroundColor(
    ctx: Context,
    color: list[float] | None = None,
    clear: bool = False,
) -> list[TextContent]:
    """set spreadsheet foreground color"""
    try:
        return run_toolbar_tool("Spreadsheet_ForegroundColor", color, clear)
    except Exception as exc:
        return toolbar_failure_text("Spreadsheet_ForegroundColor", exc)
