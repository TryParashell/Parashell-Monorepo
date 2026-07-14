from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_from_part_shape",
    "freecad_name": "Mesh_FromPartShape",
    "label": "Mesh From Shape",
    "kind": "command",
    "command": "Mesh_FromPartShape",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_from_part_shape(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
