from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Assembly_InsertNewPart(ctx: Context) -> list[TextContent]:
    """run new part"""
    try:
        return run_toolbar_tool("Assembly_InsertNewPart")
    except Exception as exc:
        return toolbar_failure_text("Assembly_InsertNewPart", exc)
