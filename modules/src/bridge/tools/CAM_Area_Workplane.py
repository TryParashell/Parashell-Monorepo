from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def CAM_Area_Workplane(ctx: Context) -> list[TextContent]:
    """run area workplane"""
    try:
        return run_toolbar_tool("CAM_Area_Workplane")
    except Exception as exc:
        return toolbar_failure_text("CAM_Area_Workplane", exc)
