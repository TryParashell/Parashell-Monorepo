from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def FEM_ConstraintElectromagnetic(ctx: Context) -> list[TextContent]:
    """run electromagnetic boundary condition"""
    try:
        return run_toolbar_tool("FEM_ConstraintElectromagnetic")
    except Exception as exc:
        return toolbar_failure_text("FEM_ConstraintElectromagnetic", exc)
