from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_merge",
    "freecad_name": "Mesh_Merge",
    "label": "Merge",
    "kind": "command",
    "command": "Mesh_Merge",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_merge(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
