from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Points_PolyCut(ctx: Context) -> list[TextContent]:
    """run cut point cloud"""
    try:
        return run_toolbar_tool("Points_PolyCut")
    except Exception as exc:
        return toolbar_failure_text("Points_PolyCut", exc)
