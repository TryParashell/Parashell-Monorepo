from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def mesh_section_by_plane(ctx: Context) -> list[TextContent]:
    """run section from plane"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.mesh_section_by_plane()
        )
    except Exception as exc:
        return toolbar_failure_text("mesh_section_by_plane", exc)
