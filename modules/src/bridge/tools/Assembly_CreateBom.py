from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Assembly_CreateBom(ctx: Context) -> list[TextContent]:
    """run bill of materials"""
    try:
        return run_toolbar_tool("Assembly_CreateBom")
    except Exception as exc:
        return toolbar_failure_text("Assembly_CreateBom", exc)
