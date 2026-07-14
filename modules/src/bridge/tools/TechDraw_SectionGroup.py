from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def TechDraw_SectionGroup(ctx: Context) -> list[TextContent]:
    """run section view simple or complex"""
    try:
        return run_toolbar_tool("TechDraw_SectionGroup")
    except Exception as exc:
        return toolbar_failure_text("TechDraw_SectionGroup", exc)
