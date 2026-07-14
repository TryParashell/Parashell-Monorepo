from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import get_parashell_connection, mcp
from toolbar_tool import toolbar_failure_text, toolbar_result_text


@mcp.tool()
def assembly_create_joint_revolute(ctx: Context) -> list[TextContent]:
    """run revolute joint"""
    try:
        return toolbar_result_text(
            get_parashell_connection().server.assembly_create_joint_revolute()
        )
    except Exception as exc:
        return toolbar_failure_text("assembly_create_joint_revolute", exc)
