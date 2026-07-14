from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Reen_ApproxSurface(ctx: Context) -> list[TextContent]:
    """run approximate b spline surface"""
    try:
        return run_toolbar_tool("Reen_ApproxSurface")
    except Exception as exc:
        return toolbar_failure_text("Reen_ApproxSurface", exc)
