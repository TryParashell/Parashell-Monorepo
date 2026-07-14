from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Sketcher_CompModifyKnotMultiplicity(ctx: Context) -> list[TextContent]:
    """run modify knot multiplicity"""
    try:
        return run_toolbar_tool("Sketcher_CompModifyKnotMultiplicity")
    except Exception as exc:
        return toolbar_failure_text("Sketcher_CompModifyKnotMultiplicity", exc)
