import json
from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent
from bridge import (
    ToolResponse,
    add_screenshot_if_available,
    get_parashell_connection,
    logger,
    mcp,
    state,
    text_response,
)


@mcp.tool()
def recompute_document(
    ctx: Context,
    doc_name: str | None = None,
    force: bool = False,
    clear_redo: bool = False,
) -> list[TextContent | ImageContent]:
    """recompute document"""
    try:
        parashell = get_parashell_connection()
        res = parashell.recompute_document(doc_name, force, clear_redo)
        screenshot = parashell.get_active_screenshot()
        if res.get("success"):
            results = res.get("results", [])
            total_recomputed = sum(int(r.get("objects_recomputed", 0)) for r in results)
            total_unhealthy = sum(int(r.get("unhealthy_count", 0)) for r in results)
            doc_summaries = ", ".join(
                f"{r.get('document', '?')}: {r.get('objects_recomputed', 0)} recomputed, "
                f"{r.get('unhealthy_count', 0)} unhealthy"
                for r in results
            )
            header = (
                f"Recompute complete across {len(results)} document(s). "
                f"Total objects recomputed: {total_recomputed}. "
                f"Total unhealthy objects: {total_unhealthy}. "
                f"[{doc_summaries}]"
            )
            response: ToolResponse = [
                TextContent(type="text", text=header),
                TextContent(
                    type="text",
                    text=json.dumps(
                        {"results": results}, ensure_ascii=False, indent=2, default=str
                    ),
                ),
            ]
        else:
            response = text_response(f"Failed to recompute: {res.get('error')}")
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"Failed to recompute: {e}")
        return text_response(f"Failed to recompute: {e}")
