from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "tech_draw_geometric_hatch",
    "freecad_name": "TechDraw_GeometricHatch",
    "label": "Geometric Hatch",
    "kind": "command",
    "command": "TechDraw_GeometricHatch",
    "index": 0,
    "workbench_id": "TechDrawWorkbench",
    "conditions": (),
}


@rpc_method
def tech_draw_geometric_hatch(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
