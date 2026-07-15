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
def make_padded_rectangle(
    ctx: Context,
    doc_name: str,
    length: float,
    width: float,
    height: float,
    body_name: str = "Body",
    sketch_name: str = "Sketch",
    pad_name: str = "Pad",
    placement: dict[str, Any] | None = None,
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """Build a rectangular block the constraint-driven PartDesign way in one call.

    Creates (or reuses) a PartDesign::Body, adds a fully-constrained rectangular
    sketch attached to the body's XY origin plane, pads it to the given height,
    and sets Body.Tip. Pass equal length/width/height for a cube. This is the
    high-level tool for 'make a cube' or 'make a 50x30x20 block' requests, so you
    never hand-roll sketch geometry, redundant constraints, or Body Group/Tip
    wiring.
    """
    params: dict[str, Any] = {
        "length": length,
        "width": width,
        "height": height,
        "body_name": body_name,
        "sketch_name": sketch_name,
        "pad_name": pad_name,
    }
    if placement is not None:
        params["placement"] = placement
    try:
        parashell = get_parashell_connection()
        res = parashell.make_padded_rectangle(doc_name, params, recompute)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(
                f"make_padded_rectangle failed: {res.get('error')}"
            )
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"make_padded_rectangle failed: {e}")
        return text_response(f"make_padded_rectangle failed: {e}")
