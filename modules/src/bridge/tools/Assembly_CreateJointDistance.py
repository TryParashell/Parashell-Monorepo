from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Assembly_CreateJointDistance(ctx: Context) -> list[TextContent]:
    """run distance joint"""
    try:
        return run_toolbar_tool("Assembly_CreateJointDistance")
    except Exception as exc:
        return toolbar_failure_text("Assembly_CreateJointDistance", exc)
