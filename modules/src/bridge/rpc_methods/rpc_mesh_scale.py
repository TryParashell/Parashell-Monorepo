from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_scale",
    "freecad_name": "Mesh_Scale",
    "label": "Scale",
    "kind": "command",
    "command": "Mesh_Scale",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_scale(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
