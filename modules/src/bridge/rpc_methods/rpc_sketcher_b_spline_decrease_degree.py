from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_b_spline_decrease_degree",
    "freecad_name": "Sketcher_BSplineDecreaseDegree",
    "label": "Decrease B-Spline Degree",
    "kind": "command",
    "command": "Sketcher_BSplineDecreaseDegree",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_b_spline_decrease_degree(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
