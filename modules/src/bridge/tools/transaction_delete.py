from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, json_response, logger, mcp, text_response


@mcp.tool()
def transaction_delete(
    ctx: Context,
    transaction_id: str,
) -> list[TextContent]:
    """transaction delete"""
    try:
        res = get_parashell_connection().transaction_delete(transaction_id)
        if not res.get("success"):
            return json_response(
                {
                    "ok": False,
                    "status": res.get("status", "error"),
                    "transaction_id": transaction_id,
                    "error": res.get("error"),
                }
            )
        return json_response(
            {
                "ok": True,
                "status": res.get("status"),
                "deleted": res["deleted"],
                "document": res["document"],
            }
        )
    except Exception as e:
        logger.error(f"transaction_delete failed: {e}")
        return text_response(f"transaction_delete failed: {e}")
