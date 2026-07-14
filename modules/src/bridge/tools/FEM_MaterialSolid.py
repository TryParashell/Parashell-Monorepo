from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def FEM_MaterialSolid(ctx: Context) -> list[TextContent]:
    """run solid material"""
    try:
        return run_toolbar_tool("FEM_MaterialSolid")
    except Exception as exc:
        return toolbar_failure_text("FEM_MaterialSolid", exc)
