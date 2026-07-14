from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def BIM_Shape2DCut(ctx: Context) -> list[TextContent]:
    """run section cut"""
    try:
        return run_toolbar_tool("BIM_Shape2DCut")
    except Exception as exc:
        return toolbar_failure_text("BIM_Shape2DCut", exc)
