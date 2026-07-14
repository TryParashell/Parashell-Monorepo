from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Robot_RestoreHomePos(ctx: Context) -> list[TextContent]:
    """run move to home"""
    try:
        return run_toolbar_tool("Robot_RestoreHomePos")
    except Exception as exc:
        return toolbar_failure_text("Robot_RestoreHomePos", exc)
