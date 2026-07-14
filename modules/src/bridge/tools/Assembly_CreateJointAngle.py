from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Assembly_CreateJointAngle(ctx: Context) -> list[TextContent]:
    """run angle joint"""
    try:
        return run_toolbar_tool("Assembly_CreateJointAngle")
    except Exception as exc:
        return toolbar_failure_text("Assembly_CreateJointAngle", exc)
