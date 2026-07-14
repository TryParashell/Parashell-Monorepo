from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def bim_boolean_tools(ctx: Context) -> list[TextContent]:
    """run boolean tools"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.bim_boolean_tools()
        )
    except Exception as exc:
        return toolbar_failure_text("bim_boolean_tools", exc)
