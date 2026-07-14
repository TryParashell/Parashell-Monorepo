from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Mesh_RemeshGmsh(ctx: Context) -> list[TextContent]:
    """run refinement"""
    try:
        return run_toolbar_tool("Mesh_RemeshGmsh")
    except Exception as exc:
        return toolbar_failure_text("Mesh_RemeshGmsh", exc)
