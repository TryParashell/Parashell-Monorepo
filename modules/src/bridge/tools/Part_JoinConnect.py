from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Part_JoinConnect(ctx: Context) -> list[TextContent]:
    """run connect shapes"""
    try:
        return run_toolbar_tool("Part_JoinConnect")
    except Exception as exc:
        return toolbar_failure_text("Part_JoinConnect", exc)
