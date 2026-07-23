from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def part_design_polar_pattern(ctx: Context) -> list[TextContent]:
    """run polar pattern using its axis property"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.part_design_polar_pattern()
        )
    except Exception as exc:
        return toolbar_failure_text("part_design_polar_pattern", exc)
