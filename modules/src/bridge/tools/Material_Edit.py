from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Material_Edit(ctx: Context) -> list[TextContent]:
    """run edit"""
    try:
        return run_toolbar_tool("Material_Edit")
    except Exception as exc:
        return toolbar_failure_text("Material_Edit", exc)
