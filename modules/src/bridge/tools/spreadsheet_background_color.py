from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def spreadsheet_background_color(
    ctx: Context,
    color: list[float] | None = None,
    clear: bool = False,
) -> list[TextContent]:
    """set spreadsheet background color"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.spreadsheet_background_color(color, clear)
        )
    except Exception as exc:
        return toolbar_failure_text("spreadsheet_background_color", exc)
