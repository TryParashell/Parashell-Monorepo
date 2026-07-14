from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Surface_GeomFillSurface(ctx: Context) -> list[TextContent]:
    """run fill boundary curves"""
    try:
        return run_toolbar_tool("Surface_GeomFillSurface")
    except Exception as exc:
        return toolbar_failure_text("Surface_GeomFillSurface", exc)
