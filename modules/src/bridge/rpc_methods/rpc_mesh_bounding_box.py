from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_bounding_box",
    "freecad_name": "Mesh_BoundingBox",
    "label": "Bounding Box Info",
    "kind": "command",
    "command": "Mesh_BoundingBox",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_bounding_box(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
