from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Mesh_EvaluateSolid(ctx: Context) -> list[TextContent]:
    """run evaluate solid"""
    try:
        return run_toolbar_tool("Mesh_EvaluateSolid")
    except Exception as exc:
        return toolbar_failure_text("Mesh_EvaluateSolid", exc)
