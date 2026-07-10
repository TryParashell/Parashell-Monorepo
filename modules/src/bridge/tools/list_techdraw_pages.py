from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, json_response, logger, mcp, text_response


@mcp.tool()
def list_techdraw_pages(ctx: Context, doc_name: str | None = None) -> list[TextContent]:
    """list techdraw pages"""
    try:
        result = get_parashell_connection().list_techdraw_pages(doc_name)
        if not result.get("success"):
            return text_response(result.get("error", "Could not list TechDraw pages."))
        pages = result.get("pages") or []
        if not pages:
            return text_response(
                f"Document '{result.get('document')}' has no TechDraw pages. "
                "Create one with execute_code (App.activeDocument().addObject"
                "('TechDraw::DrawPage', 'Page') plus a template and views)."
            )
        return json_response(result)
    except Exception as e:
        logger.error(f"Failed to list TechDraw pages: {e}")
        return text_response(f"Failed to list TechDraw pages: {e}")
