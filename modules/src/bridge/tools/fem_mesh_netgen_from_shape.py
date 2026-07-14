from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def fem_mesh_netgen_from_shape(ctx: Context) -> list[TextContent]:
    """run mesh from shape by netgen"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.fem_mesh_netgen_from_shape()
        )
    except Exception as exc:
        return toolbar_failure_text("fem_mesh_netgen_from_shape", exc)
