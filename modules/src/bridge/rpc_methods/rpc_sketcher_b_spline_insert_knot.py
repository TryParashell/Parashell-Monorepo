from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_b_spline_insert_knot",
    "freecad_name": "Sketcher_BSplineInsertKnot",
    "label": "Insert Knot",
    "kind": "command",
    "command": "Sketcher_BSplineInsertKnot",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_b_spline_insert_knot(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
