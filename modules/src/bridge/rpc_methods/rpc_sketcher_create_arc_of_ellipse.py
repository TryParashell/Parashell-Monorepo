from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "sketcher_create_arc_of_ellipse",
    "freecad_name": "Sketcher_CreateArcOfEllipse",
    "label": "Elliptical Arc",
    "kind": "command",
    "command": "Sketcher_CreateArcOfEllipse",
    "index": 0,
    "workbench_id": "SketcherWorkbench",
    "conditions": (),
}


@rpc_method
def sketcher_create_arc_of_ellipse(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
