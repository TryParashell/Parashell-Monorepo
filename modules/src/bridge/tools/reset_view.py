from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent
from bridge import (
    _is_valid_png_b64,
    get_parashell_connection,
    logger,
    make_image_content,
    mcp,
    text_response,
)


@mcp.tool()
def reset_view(
    ctx: Context,
    get_screenshot: bool = True,
    width: int | None = None,
    height: int | None = None,
) -> list[ImageContent | TextContent]:
    """reset view"""
    try:
        parashell = get_parashell_connection()
        result = parashell.reset_view(get_screenshot, width, height)

        if not result.get("success"):
            return text_response(f"reset_view failed: {result.get('error')}")

        screenshot = result.get("screenshot")
        if screenshot and _is_valid_png_b64(screenshot):
            return [
                TextContent(type="text", text="View reset to isometric with fit-all."),
                make_image_content(screenshot),
            ]
        return text_response("View reset to isometric with fit-all.")
    except Exception as e:
        logger.error(f"reset_view failed: {e}")
        return text_response(f"Failed to reset view: {str(e)}")
