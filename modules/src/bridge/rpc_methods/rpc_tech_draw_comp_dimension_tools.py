from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_comp_dimension_tools",
    "freecad_name": "TechDraw_CompDimensionTools",
    "label": "Dimension",
    "kind": "command",
    "command": "TechDraw_CompDimensionTools",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (
        "SingleDimensioningTool=true and SeparatedDimensioningTools=false "
        "(defaults)",
    ),
}


@rpc_method
def tech_draw_comp_dimension_tools(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
