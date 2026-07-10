from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent
from typing import Any, Literal
from bridge import (
    _is_valid_png_b64,
    get_parashell_connection,
    logger,
    make_image_content,
    mcp,
    text_response,
)


@mcp.tool()
def move_viewport(
    ctx: Context,
    action: Literal[
        "fit_all",
        "zoom_in",
        "zoom_out",
        "zoom_to_object",
        "navicube",
        "pan",
        "rotate",
        "set_camera",
    ],
    params: dict[str, Any] | None = None,
    get_screenshot: bool = True,
    width: int | None = None,
    height: int | None = None,
) -> list[ImageContent | TextContent]:
    """move viewport"""
    try:
        parashell = get_parashell_connection()
        result = parashell.move_viewport(
            action, params or {}, get_screenshot, width, height
        )

        if not result.get("success"):
            return text_response(
                f"Viewport action '{action}' failed: {result.get('error')}"
            )

        screenshot = result.get("screenshot")
        if screenshot and _is_valid_png_b64(screenshot):
            return [
                TextContent(
                    type="text",
                    text=f"Viewport action '{action}' applied successfully.",
                ),
                make_image_content(screenshot),
            ]
        return text_response(f"Viewport action '{action}' applied successfully.")
    except Exception as e:
        logger.error(f"move_viewport failed: {e}")
        return text_response(f"Failed to perform viewport action '{action}': {str(e)}")
