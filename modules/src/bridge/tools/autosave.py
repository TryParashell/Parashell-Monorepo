from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import (
    _format_autosave_summary,
    get_parashell_connection,
    logger,
    mcp,
    text_response,
)


@mcp.tool()
def autosave(
    ctx: Context,
    doc_name: str | None = None,
    fallback_dir: str | None = None,
) -> list[TextContent]:
    """autosave"""
    try:
        parashell = get_parashell_connection()
        res = parashell.autosave(doc_name, fallback_dir)
        if res.get("success"):
            return text_response(_format_autosave_summary(res))
        return text_response(f"Autosave failed: {res.get('error', 'unknown error')}")
    except Exception as e:
        logger.error(f"Autosave failed: {str(e)}")
        return text_response(f"Autosave failed: {str(e)}")
