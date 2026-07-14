from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def mesh_build_regular_solid(ctx: Context) -> list[TextContent]:
    """run regular solid"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.mesh_build_regular_solid()
        )
    except Exception as exc:
        return toolbar_failure_text("mesh_build_regular_solid", exc)
