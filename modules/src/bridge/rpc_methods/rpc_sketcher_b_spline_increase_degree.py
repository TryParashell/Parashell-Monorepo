from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_b_spline_increase_degree",
    "freecad_name": "Sketcher_BSplineIncreaseDegree",
    "label": "Increase B-Spline Degree",
    "kind": "command",
    "command": "Sketcher_BSplineIncreaseDegree",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_b_spline_increase_degree(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
