from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Part_Sphere(ctx: Context) -> list[TextContent]:
    """run sphere"""
    try:
        return run_toolbar_tool("Part_Sphere")
    except Exception as exc:
        return toolbar_failure_text("Part_Sphere", exc)
