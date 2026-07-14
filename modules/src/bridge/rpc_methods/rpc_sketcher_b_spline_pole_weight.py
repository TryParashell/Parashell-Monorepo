from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_b_spline_pole_weight",
    "freecad_name": "Sketcher_BSplinePoleWeight",
    "label": "Toggle B-Spline Control Point Weight",
    "kind": "command",
    "command": "Sketcher_BSplinePoleWeight",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_b_spline_pole_weight(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
