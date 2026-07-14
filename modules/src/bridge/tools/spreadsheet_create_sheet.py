from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def spreadsheet_create_sheet(ctx: Context) -> list[TextContent]:
    """run new spreadsheet"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.spreadsheet_create_sheet()
        )
    except Exception as exc:
        return toolbar_failure_text("spreadsheet_create_sheet", exc)
