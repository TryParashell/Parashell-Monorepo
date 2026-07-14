from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_create_3_point_arc",
    "freecad_name": "Sketcher_Create3PointArc",
    "label": "Arc From 3 Points",
    "kind": "command",
    "command": "Sketcher_Create3PointArc",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_create_3_point_arc(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
