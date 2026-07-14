from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Draft_LayerManager(ctx: Context) -> list[TextContent]:
    """run manage layers"""
    try:
        return run_toolbar_tool("Draft_LayerManager")
    except Exception as exc:
        return toolbar_failure_text("Draft_LayerManager", exc)
