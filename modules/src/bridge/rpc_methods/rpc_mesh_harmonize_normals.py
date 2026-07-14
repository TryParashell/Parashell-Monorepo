from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_harmonize_normals",
    "freecad_name": "Mesh_HarmonizeNormals",
    "label": "Harmonize Normals",
    "kind": "command",
    "command": "Mesh_HarmonizeNormals",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_harmonize_normals(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
