from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def Mesh_SectionByPlane(ctx: Context) -> list[TextContent]:
    """run section from plane"""
    try:
        return run_toolbar_tool("Mesh_SectionByPlane")
    except Exception as exc:
        return toolbar_failure_text("Mesh_SectionByPlane", exc)
