from mcp.server.fastmcp import Context
from mcp.types import TextContent
from bridge import get_parashell_connection, json_response, logger, mcp, text_response


@mcp.tool()
def transaction_create(
    ctx: Context,
    doc_name: str,
    label: str | None = None,
    reason: str | None = None,
) -> list[TextContent]:
    """transaction create"""
    try:
        res = get_parashell_connection().transaction_create(doc_name, label, reason)
        if not res.get("success"):
            return json_response(
                {
                    "ok": False,
                    "status": res.get("status", "error"),
                    "error": res.get("error"),
                }
            )
        return json_response(
            {"ok": True, "status": res.get("status"), "transaction": res["transaction"]}
        )
    except Exception as e:
        logger.error(f"transaction_create failed: {e}")
        return text_response(f"transaction_create failed: {e}")
