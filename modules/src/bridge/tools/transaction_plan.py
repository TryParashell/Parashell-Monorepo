from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, json_response, logger, mcp, text_response


@mcp.tool()
def transaction_plan(
    ctx: Context,
    transaction_id: str,
) -> list[TextContent]:
    """transaction plan"""
    try:
        res = get_parashell_connection().transaction_plan(transaction_id)
        if not res.get("success"):
            return json_response(
                {
                    "ok": False,
                    "status": res.get("status", "error"),
                    "error": res.get("error"),
                }
            )
        return json_response(
            {
                "ok": True,
                "status": res.get("status"),
                "transaction": res["transaction"],
                "plan": res["plan"],
                "summary": res["summary"],
                "transaction_status": res.get("transaction_status"),
                "actionable": res.get("actionable"),
                "note": res.get("note"),
            }
        )
    except Exception as e:
        logger.error(f"transaction_plan failed: {e}")
        return text_response(f"transaction_plan failed: {e}")
