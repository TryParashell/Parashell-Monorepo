from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent
from bridge import (
    add_screenshot_if_available,
    get_parashell_connection,
    json_response,
    logger,
    mcp,
    state,
    text_response,
)


@mcp.tool()
def transaction_apply(
    ctx: Context,
    transaction_id: str,
) -> list[TextContent | ImageContent]:
    """transaction apply"""
    try:
        parashell = get_parashell_connection()
        res = parashell.transaction_apply(transaction_id)
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = json_response(
                {
                    "ok": False,
                    "status": res.get("status", "error"),
                    "error": res.get("error"),
                }
            )
        else:
            transaction = res["transaction"]
            response = json_response(
                {
                    "ok": True,
                    "status": res.get("status"),
                    "applied": True,
                    "idempotent": res.get("idempotent", False),
                    "transaction_status": transaction.get("status"),
                    "transaction": transaction,
                    "changes": res["applied"],
                    "summary": res["summary"],
                    "autosave": res["autosave"],
                    "checkpoint": res.get("checkpoint"),
                }
            )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"transaction_apply failed: {e}")
        return text_response(f"transaction_apply failed: {e}")
