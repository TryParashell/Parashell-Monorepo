from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def BIM_Leader(ctx: Context) -> list[TextContent]:
    """run leader"""
    try:
        return run_toolbar_tool("BIM_Leader")
    except Exception as exc:
        return toolbar_failure_text("BIM_Leader", exc)
