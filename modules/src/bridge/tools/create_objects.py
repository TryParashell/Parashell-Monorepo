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
    """Batch-create objects from a list of item specs.

    Each item is a dict with 'Type' (required, a FreeCAD TypeId), optional
    'Name', 'Analysis', and 'Properties'. For Sketcher::SketchObject and
    PartDesign::* features, add a 'Body' (aliases: 'body', 'ParentBody',
    'parent_body') field naming a PartDesign::Body to create the object inside
    that body's feature chain via the native ``body.newObject`` path — this
    wires Group, Tip (solid features only), BaseFeature chaining, and
    visibility so the body computes. Without 'Body', the object is created
    loose via ``doc.addObject``.
    """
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
