from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def FEM_MeshDistance(ctx: Context) -> list[TextContent]:
    """run distance based refinement"""
    try:
        return run_toolbar_tool("FEM_MeshDistance")
    except Exception as exc:
        return toolbar_failure_text("FEM_MeshDistance", exc)
