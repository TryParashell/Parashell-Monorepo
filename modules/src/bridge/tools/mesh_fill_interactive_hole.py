from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def mesh_fill_interactive_hole(ctx: Context) -> list[TextContent]:
    """run close hole"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.mesh_fill_interactive_hole()
        )
    except Exception as exc:
        return toolbar_failure_text("mesh_fill_interactive_hole", exc)
