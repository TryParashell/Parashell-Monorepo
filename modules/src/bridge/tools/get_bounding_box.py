from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, json_response, logger, mcp, text_response


@mcp.tool()
def get_bounding_box(
    ctx: Context,
    doc_name: str,
    target: str,
) -> list[TextContent]:
    """get bounding box"""
    try:
        res = get_parashell_connection().get_bounding_box(doc_name, target)
        if not res.get("success"):
            return text_response(f"get_bounding_box failed: {res.get('error')}")
        return json_response(
            {
                "object": res.get("object"),
                "subelement": res.get("subelement", ""),
                "bbox": res.get("bbox"),
            }
        )
    except Exception as e:
        logger.error(f"get_bounding_box failed: {e}")
        return text_response(f"get_bounding_box failed: {e}")
