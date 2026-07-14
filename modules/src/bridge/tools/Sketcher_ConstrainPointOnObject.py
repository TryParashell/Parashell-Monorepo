from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Sketcher_ConstrainPointOnObject(ctx: Context) -> list[TextContent]:
    """run point on object constraint"""
    try:
        return run_toolbar_tool("Sketcher_ConstrainPointOnObject")
    except Exception as exc:
        return toolbar_failure_text("Sketcher_ConstrainPointOnObject", exc)
