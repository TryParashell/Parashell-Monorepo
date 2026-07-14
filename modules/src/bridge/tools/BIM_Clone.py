from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def BIM_Clone(ctx: Context) -> list[TextContent]:
    """run clone"""
    try:
        return run_toolbar_tool("BIM_Clone")
    except Exception as exc:
        return toolbar_failure_text("BIM_Clone", exc)
