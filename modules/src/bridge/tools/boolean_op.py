from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent
from typing import Literal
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
def boolean_op(
    ctx: Context,
    doc_name: str,
    operation: Literal["union", "cut", "intersect"],
    operands: list[str],
    result_name: str | None = None,
    delete_operands: bool = False,
    recompute: bool = True,
    verify_growth: bool = True,
) -> list[TextContent | ImageContent]:
    """boolean op"""
    try:
        parashell = get_parashell_connection()
        res = parashell.boolean_op(
            doc_name,
            operation,
            operands,
            result_name,
            delete_operands,
            recompute,
            verify_growth,
        )
        screenshot = parashell.get_active_screenshot()
        response = json_response({k: v for k, v in res.items() if k != "success"})
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"boolean_op failed: {e}")
        return text_response(f"boolean_op failed: {e}")
