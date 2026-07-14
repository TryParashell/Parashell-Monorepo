from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def fem_post_filter_data_along_line(ctx: Context) -> list[TextContent]:
    """run line clip filter"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.fem_post_filter_data_along_line()
        )
    except Exception as exc:
        return toolbar_failure_text("fem_post_filter_data_along_line", exc)
