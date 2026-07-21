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
def transaction_cancel(
    ctx: Context,
    transaction_id: str,
) -> list[TextContent | ImageContent]:
    """transaction cancel"""
    try:
        parashell = get_parashell_connection()
        res = parashell.transaction_cancel(transaction_id)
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
            response = json_response(
                {
                    "ok": True,
                    "status": res.get("status"),
                    "idempotent": res.get("idempotent", False),
                    "transaction": res["transaction"],
                }
            )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"transaction_cancel failed: {e}")
        return text_response(f"transaction_cancel failed: {e}")
