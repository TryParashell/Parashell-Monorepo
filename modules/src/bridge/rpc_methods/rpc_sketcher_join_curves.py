from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_join_curves",
    "freecad_name": "Sketcher_JoinCurves",
    "label": "Join Curves",
    "kind": "command",
    "command": "Sketcher_JoinCurves",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_join_curves(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
