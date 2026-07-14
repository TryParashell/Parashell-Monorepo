from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def BIM_GenericTools(ctx: Context) -> list[TextContent]:
    """run generic 3d tools"""
    try:
        return run_toolbar_tool("BIM_GenericTools")
    except Exception as exc:
        return toolbar_failure_text("BIM_GenericTools", exc)
