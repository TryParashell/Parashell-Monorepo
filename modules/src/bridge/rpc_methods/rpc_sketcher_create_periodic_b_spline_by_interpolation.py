from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_create_periodic_b_spline_by_interpolation",
    "freecad_name": "Sketcher_CreatePeriodicBSplineByInterpolation",
    "label": "Periodic B-Spline From Knots",
    "kind": "command",
    "command": "Sketcher_CreatePeriodicBSplineByInterpolation",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_create_periodic_b_spline_by_interpolation(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
