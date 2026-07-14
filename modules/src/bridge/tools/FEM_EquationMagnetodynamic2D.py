from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def FEM_EquationMagnetodynamic2D(ctx: Context) -> list[TextContent]:
    """run magnetodynamic 2d equation"""
    try:
        return run_toolbar_tool("FEM_EquationMagnetodynamic2D")
    except Exception as exc:
        return toolbar_failure_text("FEM_EquationMagnetodynamic2D", exc)
