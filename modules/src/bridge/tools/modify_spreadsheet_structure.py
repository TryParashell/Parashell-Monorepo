from mcp.server.fastmcp import Context
from mcp.types import TextContent
from typing import Literal
from bridge import get_parashell_connection, logger, mcp, text_response


@mcp.tool()
def modify_spreadsheet_structure(
    ctx: Context,
    doc_name: str,
    sheet_name: str,
    operation: Literal[
        "insert_rows", "remove_rows", "insert_columns", "remove_columns"
    ],
    index: str,
    count: int = 1,
    recompute: bool = True,
) -> list[TextContent]:
    """modify spreadsheet structure"""
    try:
        res = get_parashell_connection().modify_spreadsheet_structure(
            doc_name, sheet_name, operation, index, count, recompute
        )
        if not res.get("success"):
            return text_response(
                f"modify_spreadsheet_structure failed: {res.get('error')}"
            )
        return text_response(
            f"{operation} ({res.get('count')}) at '{res.get('index')}' "
            f"applied to '{sheet_name}'."
        )
    except Exception as e:
        logger.error(f"modify_spreadsheet_structure failed: {e}")
        return text_response(f"modify_spreadsheet_structure failed: {e}")
