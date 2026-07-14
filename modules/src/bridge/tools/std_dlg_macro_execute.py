from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def std_dlg_macro_execute(ctx: Context) -> list[TextContent]:
    """run macros"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.std_dlg_macro_execute()
        )
    except Exception as exc:
        return toolbar_failure_text("std_dlg_macro_execute", exc)
