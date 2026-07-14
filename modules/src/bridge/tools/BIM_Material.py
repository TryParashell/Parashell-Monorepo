from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def BIM_Material(ctx: Context) -> list[TextContent]:
    """run material"""
    try:
        return run_toolbar_tool("BIM_Material")
    except Exception as exc:
        return toolbar_failure_text("BIM_Material", exc)
