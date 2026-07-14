from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def TechDraw_ExtensionShortenLine(ctx: Context) -> list[TextContent]:
    """run shorten line"""
    try:
        return run_toolbar_tool("TechDraw_ExtensionShortenLine")
    except Exception as exc:
        return toolbar_failure_text("TechDraw_ExtensionShortenLine", exc)
