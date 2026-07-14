from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_trim_by_plane",
    "freecad_name": "Mesh_TrimByPlane",
    "label": "Trim With Plane",
    "kind": "command",
    "command": "Mesh_TrimByPlane",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_trim_by_plane(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
