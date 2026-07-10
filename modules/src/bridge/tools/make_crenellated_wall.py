from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent
from typing import Any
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
def make_crenellated_wall(
    ctx: Context,
    doc_name: str,
    name: str,
    length: float,
    thickness: float,
    height: float,
    merlon_width: float,
    gap_width: float,
    merlon_height: float,
    start_with_merlon: bool = True,
    placement: dict[str, Any] | None = None,
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """make crenellated wall"""
    params = {
        "length": length,
        "thickness": thickness,
        "height": height,
        "merlon_width": merlon_width,
        "gap_width": gap_width,
        "merlon_height": merlon_height,
        "start_with_merlon": start_with_merlon,
    }
    if placement is not None:
        params["placement"] = placement
    try:
        parashell = get_parashell_connection()
        res = parashell.make_crenellated_wall(doc_name, name, params, recompute)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(
                f"make_crenellated_wall failed: {res.get('error')}"
            )
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"make_crenellated_wall failed: {e}")
        return text_response(f"make_crenellated_wall failed: {e}")
