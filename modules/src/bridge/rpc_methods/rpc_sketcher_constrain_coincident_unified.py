from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_constrain_coincident_unified",
    "freecad_name": "Sketcher_ConstrainCoincidentUnified",
    "label": "Coincident Constraint",
    "kind": "command",
    "command": "Sketcher_ConstrainCoincidentUnified",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": ("Unified Coincident=true (default)",),
}


@rpc_method
def sketcher_constrain_coincident_unified(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
