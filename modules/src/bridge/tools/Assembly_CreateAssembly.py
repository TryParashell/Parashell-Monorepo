from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Assembly_CreateAssembly(ctx: Context) -> list[TextContent]:
    """run new assembly"""
    try:
        return run_toolbar_tool("Assembly_CreateAssembly")
    except Exception as exc:
        return toolbar_failure_text("Assembly_CreateAssembly", exc)
