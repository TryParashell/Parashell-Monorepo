from mcp.server.fastmcp import Context
from mcp.types import TextContent
from typing import Any
from bridge import get_parashell_connection, logger, mcp, text_response


@mcp.tool()
def set_spreadsheet_cells(
    ctx: Context,
    doc_name: str,
    sheet_name: str,
    cells: dict[str, Any],
    recompute: bool = True,
) -> list[TextContent]:
    """set spreadsheet cells"""
    try:
        res = get_parashell_connection().set_spreadsheet_cells(
            doc_name, sheet_name, cells, recompute
        )
        if not res.get("success"):
            return text_response(f"set_spreadsheet_cells failed: {res.get('error')}")
        updated = res.get("updated", [])
        return text_response(
            f"Updated {len(updated)} cell(s) in '{sheet_name}': {', '.join(updated)}"
        )
    except Exception as e:
        logger.error(f"set_spreadsheet_cells failed: {e}")
        return text_response(f"set_spreadsheet_cells failed: {e}")
