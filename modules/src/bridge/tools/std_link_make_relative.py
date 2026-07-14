from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def std_link_make_relative(ctx: Context) -> list[TextContent]:
    """run make sub link"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.std_link_make_relative()
        )
    except Exception as exc:
        return toolbar_failure_text("std_link_make_relative", exc)
