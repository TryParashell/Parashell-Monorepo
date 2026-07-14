from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_intersection",
    "freecad_name": "Sketcher_Intersection",
    "label": "External Intersection",
    "kind": "command",
    "command": "Sketcher_Intersection",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_intersection(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
