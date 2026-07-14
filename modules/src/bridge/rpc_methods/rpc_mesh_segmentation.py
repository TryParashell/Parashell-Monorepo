from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_segmentation",
    "freecad_name": "Mesh_Segmentation",
    "label": "Segmentation",
    "kind": "command",
    "command": "Mesh_Segmentation",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_segmentation(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
