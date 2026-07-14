from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_b_spline_increase_knot_multiplicity",
    "freecad_name": "Sketcher_BSplineIncreaseKnotMultiplicity",
    "label": "Increase Knot Multiplicity",
    "kind": "command",
    "command": "Sketcher_BSplineIncreaseKnotMultiplicity",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_b_spline_increase_knot_multiplicity(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
