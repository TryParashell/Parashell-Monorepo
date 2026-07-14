from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def draft_wire_to_b_spline(ctx: Context) -> list[TextContent]:
    """run convert wire b spline"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.draft_wire_to_b_spline()
        )
    except Exception as exc:
        return toolbar_failure_text("draft_wire_to_b_spline", exc)
