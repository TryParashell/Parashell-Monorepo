from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def surface_extend_face(ctx: Context) -> list[TextContent]:
    """run extend face"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.surface_extend_face()
        )
    except Exception as exc:
        return toolbar_failure_text("surface_extend_face", exc)
