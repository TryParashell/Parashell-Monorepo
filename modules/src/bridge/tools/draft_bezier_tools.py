from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def draft_bezier_tools(ctx: Context) -> list[TextContent]:
    """run b zier tools"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.draft_bezier_tools()
        )
    except Exception as exc:
        return toolbar_failure_text("draft_bezier_tools", exc)
