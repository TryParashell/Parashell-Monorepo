from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "open_scad_refine_shape_feature",
    "freecad_name": "OpenSCAD_RefineShapeFeature",
    "label": "Refine Shape Feature",
    "kind": "command",
    "command": "OpenSCAD_RefineShapeFeature",
    "index": 0,
    "workbench_id": "OpenSCADWorkbench",
    "conditions": (),
}


@rpc_method
def open_scad_refine_shape_feature(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
