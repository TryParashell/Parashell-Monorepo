from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_create_ellipse_by_center",
    "freecad_name": "Sketcher_CreateEllipseByCenter",
    "label": "Ellipse From Center",
    "kind": "command",
    "command": "Sketcher_CreateEllipseByCenter",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_create_ellipse_by_center(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
