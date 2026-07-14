from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def BIM_Covering(ctx: Context) -> list[TextContent]:
    """run covering"""
    try:
        return run_toolbar_tool("BIM_Covering")
    except Exception as exc:
        return toolbar_failure_text("BIM_Covering", exc)
