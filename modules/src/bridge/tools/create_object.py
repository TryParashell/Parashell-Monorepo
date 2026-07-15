from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent
from typing import Any
from bridge import (
    add_screenshot_if_available,
    get_parashell_connection,
    logger,
    mcp,
    state,
    text_response,
)


@mcp.tool()
def create_object(
    ctx: Context,
    doc_name: str,
    obj_type: str,
    obj_name: str,
    transaction_id: str,
    analysis_name: str | None = None,
    body_name: str | None = None,
    obj_properties: dict[str, Any] = None,
) -> list[TextContent | ImageContent]:
    """Create a single object in a document.

    For Sketcher::SketchObject and PartDesign::* features, pass ``body_name``
    (a PartDesign::Body name or label) to create the object inside that body's
    feature chain via the native ``body.newObject`` path. This wires Group, Tip
    (for solid features), BaseFeature chaining, and visibility exactly like the
    FreeCAD GUI, so the body's shape computes. Omitting ``body_name`` creates a
    loose document object via ``doc.addObject`` (unchanged behavior).
    """
    try:
        obj_data = {
            "Name": obj_name,
            "Type": obj_type,
            "Properties": obj_properties or {},
            "Analysis": analysis_name,
            "Body": body_name,
        }
        parashell = get_parashell_connection()
        res = parashell.create_object(doc_name, obj_data, transaction_id)
        if res["success"]:
            created_name = res["object_name"]
            if str(obj_type).startswith("Sketcher::SketchObject"):
                screenshot = parashell.get_sketch_view(doc_name, created_name)
            else:
                screenshot = parashell.get_active_screenshot()
            response = text_response(f"Object '{created_name}' created successfully")
        else:
            screenshot = parashell.get_active_screenshot()
            response = text_response(f"Failed to create object: {res['error']}")
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"Failed to create object: {str(e)}")
        return text_response(f"Failed to create object: {str(e)}")
