from mcp.server.fastmcp import Context
from mcp.types import ImageContent, TextContent
from typing import Any, Literal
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
def create_pattern(
    ctx: Context,
    doc_name: str,
    source_object: str,
    kind: Literal["circular", "linear", "grid"],
    count: int,
    params: dict[str, Any] | None = None,
    copy_mode: Literal["duplicate", "link"] = "duplicate",
    name_prefix: str | None = None,
    recompute: bool = True,
) -> list[TextContent | ImageContent]:
    """create pattern"""
    try:
        parashell = get_parashell_connection()
        res = parashell.create_pattern(
            doc_name,
            source_object,
            kind,
            count,
            params,
            copy_mode,
            name_prefix,
            recompute,
        )
        screenshot = parashell.get_active_screenshot()
        if not res.get("success"):
            response = text_response(f"create_pattern failed: {res.get('error')}")
        else:
            response = json_response(
                {
                    "source": res.get("source"),
                    "kind": res.get("kind"),
                    "count": res.get("count", 0),
                    "created": res.get("created", []),
                }
            )
        return add_screenshot_if_available(
            response, screenshot, state.only_text_feedback
        )
    except Exception as e:
        logger.error(f"create_pattern failed: {e}")
        return text_response(f"create_pattern failed: {e}")
