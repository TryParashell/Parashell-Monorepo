from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, json_response, logger, mcp, text_response


@mcp.tool()
def transaction_get(
    ctx: Context,
    transaction_id: str,
) -> list[TextContent]:
    """transaction get"""
    try:
        res = get_parashell_connection().transaction_get(transaction_id)
        if not res.get("found"):
            return json_response(
                {
                    "ok": True,
                    "status": res.get("status", "not_found"),
                    "found": False,
                    "transaction_id": transaction_id,
                    "message": res.get("message"),
                }
            )
        return json_response(
            {
                "ok": True,
                "status": res.get("status"),
                "found": True,
                "transaction": res["transaction"],
            }
        )
    except Exception as e:
        logger.error(f"transaction_get failed: {e}")
        return text_response(f"transaction_get failed: {e}")
