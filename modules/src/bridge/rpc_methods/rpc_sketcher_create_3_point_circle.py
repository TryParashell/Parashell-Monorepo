from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_create_3_point_circle",
    "freecad_name": "Sketcher_Create3PointCircle",
    "label": "Circle From 3 Points",
    "kind": "command",
    "command": "Sketcher_Create3PointCircle",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_create_3_point_circle(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
