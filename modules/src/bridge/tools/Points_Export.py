from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Points_Export(ctx: Context) -> list[TextContent]:
    """run export points"""
    try:
        return run_toolbar_tool("Points_Export")
    except Exception as exc:
        return toolbar_failure_text("Points_Export", exc)
