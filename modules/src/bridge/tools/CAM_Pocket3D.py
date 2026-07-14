from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def CAM_Pocket3D(ctx: Context) -> list[TextContent]:
    """run 3d pocket"""
    try:
        return run_toolbar_tool("CAM_Pocket3D")
    except Exception as exc:
        return toolbar_failure_text("CAM_Pocket3D", exc)
