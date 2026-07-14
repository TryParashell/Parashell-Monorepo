from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Part_ProjectionOnSurface(ctx: Context) -> list[TextContent]:
    """run project on surface"""
    try:
        return run_toolbar_tool("Part_ProjectionOnSurface")
    except Exception as exc:
        return toolbar_failure_text("Part_ProjectionOnSurface", exc)
