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
def rollback_to_transaction(
    ctx: Context,
    transaction_id: str,
) -> list[TextContent | ImageContent]:
    """rollback to transaction"""
    try:
        parashell = get_parashell_connection()
        res = parashell.rollback_to_transaction(transaction_id)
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
                    "restored_to": res["restored_to"],
                    "document": res["document"],
                    "document_identity_preserved": res.get(
                        "document_identity_preserved"
                    ),
                    "superseded": res["superseded"],
                    "autosave": res["autosave"],
                }
            )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"rollback_to_transaction failed: {e}")
        return text_response(f"rollback_to_transaction failed: {e}")
