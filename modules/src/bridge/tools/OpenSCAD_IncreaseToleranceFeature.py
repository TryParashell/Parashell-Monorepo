from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def OpenSCAD_IncreaseToleranceFeature(ctx: Context) -> list[TextContent]:
    """run increase tolerance feature"""
    try:
        return run_toolbar_tool("OpenSCAD_IncreaseToleranceFeature")
    except Exception as exc:
        return toolbar_failure_text("OpenSCAD_IncreaseToleranceFeature", exc)
