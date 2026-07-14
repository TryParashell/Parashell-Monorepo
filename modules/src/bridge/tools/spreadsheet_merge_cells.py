from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def spreadsheet_merge_cells(ctx: Context) -> list[TextContent]:
    """run merge cells"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.spreadsheet_merge_cells()
        )
    except Exception as exc:
        return toolbar_failure_text("spreadsheet_merge_cells", exc)
