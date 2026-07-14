from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def BIM_LinkMake(ctx: Context) -> list[TextContent]:
    """run make link"""
    try:
        return run_toolbar_tool("BIM_LinkMake")
    except Exception as exc:
        return toolbar_failure_text("BIM_LinkMake", exc)
