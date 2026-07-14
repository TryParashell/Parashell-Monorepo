from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_mesh_gmsh_from_shape",
    "freecad_name": "FEM_MeshGmshFromShape",
    "label": "Mesh From Shape by Gmsh",
    "kind": "command",
    "command": "FEM_MeshGmshFromShape",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_mesh_gmsh_from_shape(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
