from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent
from bridge import (
    add_screenshot_if_available,
    get_parashell_connection,
    logger,
    mcp,
    state,
    text_response,
)


@mcp.tool()
def insert_part_from_library(
    ctx: Context, relative_path: str, transaction_id: str
) -> list[TextContent | ImageContent]:
    """insert part from library"""
    try:
        parashell = get_parashell_connection()
        res = parashell.insert_part_from_library(relative_path, transaction_id)
        screenshot = parashell.get_active_screenshot()
        if res["success"]:
            response = text_response(f"Part inserted from library: {res['message']}")
        else:
            response = text_response(
                f"Failed to insert part from library: {res['error']}"
            )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"Failed to insert part from library: {str(e)}")
        return text_response(f"Failed to insert part from library: {str(e)}")
