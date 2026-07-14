from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def bim_link_make(ctx: Context) -> list[TextContent]:
    """run make link"""
    try:
        return toolbar_result_text(get_parashell_connection().server.bim_link_make())
    except Exception as exc:
        return toolbar_failure_text("bim_link_make", exc)
