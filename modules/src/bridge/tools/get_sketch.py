from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import (
    apply_output_budget,
    get_parashell_connection,
    json_response,
    logger,
    mcp,
    text_response,
)


@mcp.tool()
def get_sketch(ctx: Context, doc_name: str, sketch_name: str) -> list[TextContent]:
    """get sketch"""
    try:
        res = get_parashell_connection().get_sketch(doc_name, sketch_name)
        if res.get("success"):
            return apply_output_budget(json_response(res["sketch"]), "get_sketch")
        return text_response(f"Failed to get sketch: {res.get('error')}")
    except Exception as e:
        logger.error(f"Failed to get sketch: {e}")
        return text_response(f"Failed to get sketch: {e}")
