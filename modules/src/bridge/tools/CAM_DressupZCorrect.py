from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def CAM_DressupZCorrect(ctx: Context) -> list[TextContent]:
    """run z depth correction"""
    try:
        return run_toolbar_tool("CAM_DressupZCorrect")
    except Exception as exc:
        return toolbar_failure_text("CAM_DressupZCorrect", exc)
