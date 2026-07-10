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
def make_arch_opening(
    ctx: Context,
    doc_name: str,
    name: str,
    width: float,
    height: float,
    depth: float,
    arch_kind: Literal["round", "pointed", "flat"] = "round",
    arch_height: float | None = None,
    placement: dict[str, Any] | None = None,
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """make arch opening"""
    params: dict[str, Any] = {
        "width": width,
        "height": height,
        "depth": depth,
        "arch_kind": arch_kind,
    }
    if arch_height is not None:
        params["arch_height"] = arch_height
    if placement is not None:
        params["placement"] = placement
    try:
        parashell = get_parashell_connection()
        res = parashell.make_arch_opening(doc_name, name, params, recompute)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"make_arch_opening failed: {res.get('error')}")
        else:
            response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"make_arch_opening failed: {e}")
        return text_response(f"make_arch_opening failed: {e}")
