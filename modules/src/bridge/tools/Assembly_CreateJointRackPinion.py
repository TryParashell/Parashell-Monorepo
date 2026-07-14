from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Assembly_CreateJointRackPinion(ctx: Context) -> list[TextContent]:
    """run rack and pinion joint"""
    try:
        return run_toolbar_tool("Assembly_CreateJointRackPinion")
    except Exception as exc:
        return toolbar_failure_text("Assembly_CreateJointRackPinion", exc)
