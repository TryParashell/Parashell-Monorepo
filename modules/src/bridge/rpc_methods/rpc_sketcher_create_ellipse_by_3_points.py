from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_create_ellipse_by_3_points",
    "freecad_name": "Sketcher_CreateEllipseBy3Points",
    "label": "Ellipse From 3 Points",
    "kind": "command",
    "command": "Sketcher_CreateEllipseBy3Points",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_create_ellipse_by_3_points(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
