from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Sketcher_ConstrainCoincidentUnified(ctx: Context) -> list[TextContent]:
    """run coincident constraint"""
    try:
        return run_toolbar_tool("Sketcher_ConstrainCoincidentUnified")
    except Exception as exc:
        return toolbar_failure_text("Sketcher_ConstrainCoincidentUnified", exc)
