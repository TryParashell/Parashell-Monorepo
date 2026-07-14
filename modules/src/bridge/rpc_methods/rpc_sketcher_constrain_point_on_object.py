from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_constrain_point_on_object",
    "freecad_name": "Sketcher_ConstrainPointOnObject",
    "label": "Point-On-Object Constraint",
    "kind": "command",
    "command": "Sketcher_ConstrainPointOnObject",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": ("Unified Coincident=false",),
}


@rpc_method
def sketcher_constrain_point_on_object(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
