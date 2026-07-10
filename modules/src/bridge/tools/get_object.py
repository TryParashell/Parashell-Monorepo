from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent
from bridge import (
    add_screenshot_if_available,
    apply_output_budget,
    get_parashell_connection,
    json_response,
    logger,
    mcp,
    state,
    text_response,
)


@mcp.tool()
def get_object(
    ctx: Context, doc_name: str, obj_name: str
) -> list[TextContent | ImageContent]:
    """get object"""
    try:
        parashell = get_parashell_connection()
        screenshot = parashell.get_active_screenshot()
        response = apply_output_budget(
            json_response(parashell.get_object(doc_name, obj_name)), "get_object"
        )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"Failed to get object: {str(e)}")
        return text_response(f"Failed to get object: {str(e)}")
