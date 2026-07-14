from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def fem_constraint_initial_flow_velocity(ctx: Context) -> list[TextContent]:
    """run initial flow velocity condition"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.fem_constraint_initial_flow_velocity()
        )
    except Exception as exc:
        return toolbar_failure_text("fem_constraint_initial_flow_velocity", exc)
