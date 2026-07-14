from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def draft_select_group(ctx: Context) -> list[TextContent]:
    """run select group"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.draft_select_group()
        )
    except Exception as exc:
        return toolbar_failure_text("draft_select_group", exc)
