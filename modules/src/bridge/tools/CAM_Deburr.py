from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def CAM_Deburr(ctx: Context) -> list[TextContent]:
    """run deburr"""
    try:
        return run_toolbar_tool("CAM_Deburr")
    except Exception as exc:
        return toolbar_failure_text("CAM_Deburr", exc)
