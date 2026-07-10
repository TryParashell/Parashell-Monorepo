from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, json_response, logger, mcp, text_response


@mcp.tool()
def get_shape_info(
    ctx: Context,
    doc_name: str,
    obj_name: str,
) -> list[TextContent]:
    """get shape info"""
    try:
        res = get_parashell_connection().get_shape_info(doc_name, obj_name)
        if res.get("success"):
            return json_response(res["object"])
        return text_response(f"Failed to get shape info: {res.get('error')}")
    except Exception as e:
        logger.error(f"Failed to get shape info: {e}")
        return text_response(f"Failed to get shape info: {e}")
