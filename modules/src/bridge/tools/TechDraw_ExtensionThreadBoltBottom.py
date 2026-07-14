from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def TechDraw_ExtensionThreadBoltBottom(ctx: Context) -> list[TextContent]:
    """run cosmetic thread bolt bottom view"""
    try:
        return run_toolbar_tool("TechDraw_ExtensionThreadBoltBottom")
    except Exception as exc:
        return toolbar_failure_text("TechDraw_ExtensionThreadBoltBottom", exc)
