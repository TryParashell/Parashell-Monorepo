from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Std_LinkImportAll(ctx: Context) -> list[TextContent]:
    """run import all links"""
    try:
        return run_toolbar_tool("Std_LinkImportAll")
    except Exception as exc:
        return toolbar_failure_text("Std_LinkImportAll", exc)
