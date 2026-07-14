from __future__ import annotations

from mcp.server.fastmcp import Context
from mcp.types import TextContent

from bridge import mcp
from toolbar_tool import run_toolbar_tool, toolbar_failure_text


@mcp.tool()
def FEM_ConstraintElectricChargeDensity(ctx: Context) -> list[TextContent]:
    """run electric charge density"""
    try:
        return run_toolbar_tool("FEM_ConstraintElectricChargeDensity")
    except Exception as exc:
        return toolbar_failure_text("FEM_ConstraintElectricChargeDensity", exc)
