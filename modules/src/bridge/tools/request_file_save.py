from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, json_response, logger, mcp, text_response


@mcp.tool()
def request_file_save(
    ctx: Context,
    doc_name: str | None = None,
    suggested_name: str | None = None,
) -> list[TextContent]:
    """request file save"""
    try:
        res = get_parashell_connection().request_file_save(doc_name, suggested_name)
        if not res.get("success"):
            return text_response(f"request_file_save failed: {res.get('error')}")
        if res.get("cancelled"):
            return text_response(
                f"Save cancelled by user; '{res['document']}' is not yet saved to a "
                "chosen location."
            )
        return json_response(
            {
                "document": res["document"],
                "saved": res["saved"],
                "path": res["path"],
                "directory": res["directory"],
                "filename": res["filename"],
            }
        )
    except Exception as e:
        logger.error(f"request_file_save failed: {e}")
        return text_response(f"request_file_save failed: {e}")
