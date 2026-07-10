from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, logger, mcp, text_response


@mcp.tool()
def transaction_delete(
    ctx: Context,
    transaction_id: str,
) -> list[TextContent]:
    """transaction delete"""
    try:
        res = get_parashell_connection().transaction_delete(transaction_id)
        if not res.get("success"):
            return text_response(f"transaction_delete failed: {res.get('error')}")
        return text_response(
            f"Transaction '{res['deleted']}' deleted from '{res['document']}'."
        )
    except Exception as e:
        logger.error(f"transaction_delete failed: {e}")
        return text_response(f"transaction_delete failed: {e}")
