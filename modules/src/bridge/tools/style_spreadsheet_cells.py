from mcp.server.fastmcp import Context
from mcp.types import TextContent
from typing import Literal
from bridge import get_parashell_connection, logger, mcp, text_response


@mcp.tool()
def style_spreadsheet_cells(
    ctx: Context,
    doc_name: str,
    sheet_name: str,
    targets: list[str] | str,
    style: list[str] | None = None,
    foreground: list[float] | None = None,
    background: list[float] | None = None,
    alignment: list[str] | None = None,
    display_unit: str | None = None,
    style_options: Literal["replace", "add", "remove"] = "replace",
    recompute: bool = True,
) -> list[TextContent]:
    """style spreadsheet cells"""
    try:
        res = get_parashell_connection().style_spreadsheet_cells(
            doc_name,
            sheet_name,
            targets,
            style,
            foreground,
            background,
            alignment,
            display_unit,
            style_options,
            recompute,
        )
        if not res.get("success"):
            return text_response(f"style_spreadsheet_cells failed: {res.get('error')}")
        styled = res.get("styled", [])
        return text_response(f"Styled {len(styled)} cell(s) in '{sheet_name}'.")
    except Exception as e:
        logger.error(f"style_spreadsheet_cells failed: {e}")
        return text_response(f"style_spreadsheet_cells failed: {e}")
