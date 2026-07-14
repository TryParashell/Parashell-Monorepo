from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_b_spline_comb",
    "freecad_name": "Sketcher_BSplineComb",
    "label": "Toggle B-Spline Curvature Comb",
    "kind": "command",
    "command": "Sketcher_BSplineComb",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_b_spline_comb(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
