from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_fillup_holes",
    "freecad_name": "Mesh_FillupHoles",
    "label": "Fill Holes",
    "kind": "command",
    "command": "Mesh_FillupHoles",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_fillup_holes(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
