from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_difference",
    "freecad_name": "Mesh_Difference",
    "label": "Difference",
    "kind": "command",
    "command": "Mesh_Difference",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_difference(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
