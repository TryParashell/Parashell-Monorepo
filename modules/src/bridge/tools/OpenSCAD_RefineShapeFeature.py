from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def OpenSCAD_RefineShapeFeature(ctx: Context) -> list[TextContent]:
    """run refine shape feature"""
    try:
        return run_toolbar_tool("OpenSCAD_RefineShapeFeature")
    except Exception as exc:
        return toolbar_failure_text("OpenSCAD_RefineShapeFeature", exc)
