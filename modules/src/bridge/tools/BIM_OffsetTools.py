from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def BIM_OffsetTools(ctx: Context) -> list[TextContent]:
    """run offset tools"""
    try:
        return run_toolbar_tool("BIM_OffsetTools")
    except Exception as exc:
        return toolbar_failure_text("BIM_OffsetTools", exc)
