from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Arch_Site(ctx: Context) -> list[TextContent]:
    """run site"""
    try:
        return run_toolbar_tool("Arch_Site")
    except Exception as exc:
        return toolbar_failure_text("Arch_Site", exc)
