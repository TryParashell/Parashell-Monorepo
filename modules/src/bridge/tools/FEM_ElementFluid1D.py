from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def FEM_ElementFluid1D(ctx: Context) -> list[TextContent]:
    """run fluid section for 1d flow"""
    try:
        return run_toolbar_tool("FEM_ElementFluid1D")
    except Exception as exc:
        return toolbar_failure_text("FEM_ElementFluid1D", exc)
