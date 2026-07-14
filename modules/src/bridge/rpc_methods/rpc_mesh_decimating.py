from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_decimating",
    "freecad_name": "Mesh_Decimating",
    "label": "Decimate",
    "kind": "command",
    "command": "Mesh_Decimating",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_decimating(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
