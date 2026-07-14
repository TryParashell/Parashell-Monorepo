from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def mesh_vertex_curvature(ctx: Context) -> list[TextContent]:
    """run curvature plot"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.mesh_vertex_curvature()
        )
    except Exception as exc:
        return toolbar_failure_text("mesh_vertex_curvature", exc)
