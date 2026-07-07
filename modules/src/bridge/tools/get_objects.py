from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent
from bridge import (
    add_screenshot_if_available,
    apply_output_budget,
    get_parashell_connection,
    json_response,
    logger,
    mcp,
    state,
    text_response,
)


@mcp.tool()
def get_objects(ctx: Context, doc_name: str) -> list[TextContent | ImageContent]:
    """Get all objects in a Parashell document.

    Returns each object with its properties; sketches are summarized (geometry and
    constraint counts) — call get_sketch for full sketch detail. For a spatial digest
    of the whole scene prefer get_world_state; to read only specific fields across many
    objects, prefer execute_code with a filtered query rather than dumping everything.

    Args:
        doc_name: The name of the document.
    """
    try:
        parashell = get_parashell_connection()
        screenshot = parashell.get_active_screenshot()
        response = apply_output_budget(
            json_response(parashell.get_objects(doc_name)), "get_objects"
        )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"Failed to get objects: {str(e)}")
        return text_response(f"Failed to get objects: {str(e)}")
