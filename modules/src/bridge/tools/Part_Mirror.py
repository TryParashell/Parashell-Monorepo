from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Part_Mirror(ctx: Context) -> list[TextContent]:
    """run mirror"""
    try:
        return run_toolbar_tool("Part_Mirror")
    except Exception as exc:
        return toolbar_failure_text("Part_Mirror", exc)
