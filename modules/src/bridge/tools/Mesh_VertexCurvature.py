from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Mesh_VertexCurvature(ctx: Context) -> list[TextContent]:
    """run curvature plot"""
    try:
        return run_toolbar_tool("Mesh_VertexCurvature")
    except Exception as exc:
        return toolbar_failure_text("Mesh_VertexCurvature", exc)
