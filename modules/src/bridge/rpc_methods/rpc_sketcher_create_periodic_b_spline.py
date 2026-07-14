from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_create_periodic_b_spline",
    "freecad_name": "Sketcher_CreatePeriodicBSpline",
    "label": "Periodic B-Spline",
    "kind": "command",
    "command": "Sketcher_CreatePeriodicBSpline",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_create_periodic_b_spline(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
