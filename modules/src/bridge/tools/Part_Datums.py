from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Part_Datums(ctx: Context) -> list[TextContent]:
    """run datums"""
    try:
        return run_toolbar_tool("Part_Datums")
    except Exception as exc:
        return toolbar_failure_text("Part_Datums", exc)
