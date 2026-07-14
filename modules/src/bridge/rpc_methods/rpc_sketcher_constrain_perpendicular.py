from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_constrain_perpendicular",
    "freecad_name": "Sketcher_ConstrainPerpendicular",
    "label": "Perpendicular Constraint",
    "kind": "command",
    "command": "Sketcher_ConstrainPerpendicular",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_constrain_perpendicular(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
