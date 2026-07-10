from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent
from bridge import (
    add_screenshot_if_available,
    get_parashell_connection,
    json_response,
    logger,
    mcp,
    state,
    text_response,
)


@mcp.tool()
def create_group(
    ctx: Context,
    doc_name: str,
    name: str,
    members: list[str] | None = None,
    parent: str | None = None,
) -> list[TextContent | ImageContent]:
    """create group"""
    try:
        parashell = get_parashell_connection()
        res = parashell.create_group(doc_name, name, members or [], parent)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"create_group failed: {res.get('error')}")
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"create_group failed: {e}")
        return text_response(f"create_group failed: {e}")
