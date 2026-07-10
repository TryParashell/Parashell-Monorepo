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
def edit_sketch_geometry(
    ctx: Context,
    doc_name: str,
    sketch_name: str,
    operation: Literal["append", "replace", "delete"] = "append",
    geometry: list[dict[str, Any]] | None = None,
    delete_indices: list[int] | None = None,
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """edit sketch geometry"""
    try:
        parashell = get_parashell_connection()
        res = parashell.edit_sketch_geometry(
            doc_name, sketch_name, operation, geometry, delete_indices, recompute
        )
        screenshot = parashell.get_sketch_view(doc_name, sketch_name)
        if res.get("success"):
            response = json_response(
                {
                    "operation": operation,
                    "added_indices": res.get("added_indices", []),
                    "deleted_indices": res.get("deleted_indices", []),
                    "geometry_count": res.get("geometry_count", 0),
                }
            )
        else:
            response = text_response(
                f"Failed to edit sketch geometry: {res.get('error')}"
            )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"Failed to edit sketch geometry: {e}")
        return text_response(f"Failed to edit sketch geometry: {e}")
