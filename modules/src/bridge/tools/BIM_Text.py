from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def BIM_Text(ctx: Context) -> list[TextContent]:
    """run text"""
    try:
        return run_toolbar_tool("BIM_Text")
    except Exception as exc:
        return toolbar_failure_text("BIM_Text", exc)
