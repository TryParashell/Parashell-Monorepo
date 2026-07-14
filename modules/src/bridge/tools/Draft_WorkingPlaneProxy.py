from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Draft_WorkingPlaneProxy(ctx: Context) -> list[TextContent]:
    """run working plane proxy"""
    try:
        return run_toolbar_tool("Draft_WorkingPlaneProxy")
    except Exception as exc:
        return toolbar_failure_text("Draft_WorkingPlaneProxy", exc)
