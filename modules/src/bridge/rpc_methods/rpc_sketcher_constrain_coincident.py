from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_constrain_coincident",
    "freecad_name": "Sketcher_ConstrainCoincident",
    "label": "Coincident Constraint",
    "kind": "command",
    "command": "Sketcher_ConstrainCoincident",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": ("Unified Coincident=false",),
}


@rpc_method
def sketcher_constrain_coincident(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
