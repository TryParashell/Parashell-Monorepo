from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def sketcher_remove_axes_alignment(ctx: Context) -> list[TextContent]:
    """run remove axes alignment"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.sketcher_remove_axes_alignment()
        )
    except Exception as exc:
        return toolbar_failure_text("sketcher_remove_axes_alignment", exc)
