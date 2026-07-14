from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def mesh_segmentation_best_fit(ctx: Context) -> list[TextContent]:
    """run segmentation from best fit surfaces"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.mesh_segmentation_best_fit()
        )
    except Exception as exc:
        return toolbar_failure_text("mesh_segmentation_best_fit", exc)
