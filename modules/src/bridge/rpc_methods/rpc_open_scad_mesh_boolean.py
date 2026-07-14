from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "open_scad_mesh_boolean",
    "freecad_name": "OpenSCAD_MeshBoolean",
    "label": "Mesh Boolean",
    "kind": "command",
    "command": "OpenSCAD_MeshBoolean",
    "index": 0,
    "workbench_id": "OpenSCADWorkbench",
    "conditions": ("OpenSCAD executable found",),
}


@rpc_method
def open_scad_mesh_boolean(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
