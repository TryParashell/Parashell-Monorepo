from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_create_polyline",
    "freecad_name": "Sketcher_CreatePolyline",
    "label": "Polyline",
    "kind": "command",
    "command": "Sketcher_CreatePolyline",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": ("Unified Line Commands=false",),
}


@rpc_method
def sketcher_create_polyline(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
