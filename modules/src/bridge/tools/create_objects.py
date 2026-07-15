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
def create_objects(
    ctx: Context,
    doc_name: str,
    items: list[dict[str, Any]],
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """batch-create objects"""
    try:
        parashell = get_parashell_connection()
        res = parashell.create_objects(doc_name, items, recompute)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"Failed batch create: {res.get('error')}")
        else:
            response = json_response(
                {
                    "created_count": res.get("created_count", 0),
                    "error_count": res.get("error_count", 0),
                    "created": res.get("created", []),
                    "errors": res.get("errors", []),
                }
            )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"create_objects failed: {e}")
        return text_response(f"create_objects failed: {e}")
