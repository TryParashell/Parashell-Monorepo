from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Draft_PointLinkArray(ctx: Context) -> list[TextContent]:
    """run point link array"""
    try:
        return run_toolbar_tool("Draft_PointLinkArray")
    except Exception as exc:
        return toolbar_failure_text("Draft_PointLinkArray", exc)
