from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent
from typing import Any, Literal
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
def make_segment_between_points(
    ctx: Context,
    doc_name: str,
    name: str,
    p1: list[float],
    p2: list[float],
    cross_section: Literal["circular", "box"] = "circular",
    radius: float | None = None,
    width: float | None = None,
    height: float | None = None,
    end_caps: Literal["flat", "round"] = "flat",
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """make segment between points"""
    params: dict[str, Any] = {
        "p1": p1,
        "p2": p2,
        "cross_section": cross_section,
        "end_caps": end_caps,
    }
    if radius is not None:
        params["radius"] = radius
    if width is not None:
        params["width"] = width
    if height is not None:
        params["height"] = height
    try:
        parashell = get_parashell_connection()
        res = parashell.make_segment_between_points(doc_name, name, params, recompute)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(
                f"make_segment_between_points failed: {res.get('error')}"
            )
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"make_segment_between_points failed: {e}")
        return text_response(f"make_segment_between_points failed: {e}")
