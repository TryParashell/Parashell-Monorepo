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
def make_sketch_extrude(
    ctx: Context,
    doc_name: str,
    name: str,
    profile: list[dict[str, Any]],
    depth: float,
    direction: list[float] | None = None,
    placement: dict[str, Any] | None = None,
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """make sketch extrude"""
    params: dict[str, Any] = {
        "profile": profile,
        "depth": depth,
    }
    if direction is not None:
        params["direction"] = direction
    if placement is not None:
        params["placement"] = placement
    try:
        parashell = get_parashell_connection()
        res = parashell.make_sketch_extrude(doc_name, name, params, recompute)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"make_sketch_extrude failed: {res.get('error')}")
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"make_sketch_extrude failed: {e}")
        return text_response(f"make_sketch_extrude failed: {e}")
