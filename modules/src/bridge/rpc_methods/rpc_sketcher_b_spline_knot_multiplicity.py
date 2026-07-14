from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_b_spline_knot_multiplicity",
    "freecad_name": "Sketcher_BSplineKnotMultiplicity",
    "label": "Toggle B-Spline Knot Multiplicity",
    "kind": "command",
    "command": "Sketcher_BSplineKnotMultiplicity",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_b_spline_knot_multiplicity(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
