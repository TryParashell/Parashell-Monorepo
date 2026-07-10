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
def add_sketch_constraints(
    ctx: Context,
    doc_name: str,
    sketch_name: str,
    constraints: list[dict[str, Any]],
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """add sketch constraints"""
    try:
        parashell = get_parashell_connection()
        res = parashell.add_sketch_constraints(
            doc_name, sketch_name, constraints, recompute
        )
        screenshot = parashell.get_sketch_view(doc_name, sketch_name)
        if res.get("success"):
            response = json_response(
                {
                    "added_indices": res.get("added_indices", []),
                    "constraint_count": res.get("constraint_count", 0),
                }
            )
        else:
            response = text_response(
                f"Failed to add sketch constraints: {res.get('error')}"
            )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"Failed to add sketch constraints: {e}")
        return text_response(f"Failed to add sketch constraints: {e}")
