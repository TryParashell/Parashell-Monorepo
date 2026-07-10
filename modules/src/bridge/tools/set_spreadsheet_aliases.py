from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, json_response, logger, mcp, text_response


@mcp.tool()
def set_spreadsheet_aliases(
    ctx: Context,
    doc_name: str,
    sheet_name: str,
    aliases: dict[str, str],
    recompute: bool = True,
) -> list[TextContent]:
    """set spreadsheet aliases"""
    try:
        res = get_parashell_connection().set_spreadsheet_aliases(
            doc_name, sheet_name, aliases, recompute
        )
        if not res.get("success"):
            return text_response(f"set_spreadsheet_aliases failed: {res.get('error')}")
        return json_response({"aliases": res.get("aliases", {})})
    except Exception as e:
        logger.error(f"set_spreadsheet_aliases failed: {e}")
        return text_response(f"set_spreadsheet_aliases failed: {e}")
