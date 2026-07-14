from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def sketcher_merge_sketches(ctx: Context) -> list[TextContent]:
    """run merge sketches"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.sketcher_merge_sketches()
        )
    except Exception as exc:
        return toolbar_failure_text("sketcher_merge_sketches", exc)
