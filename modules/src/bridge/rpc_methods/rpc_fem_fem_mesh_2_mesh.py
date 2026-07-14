from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_fem_mesh_2_mesh",
    "freecad_name": "FEM_FEMMesh2Mesh",
    "label": "FEM Mesh to Mesh",
    "kind": "command",
    "command": "FEM_FEMMesh2Mesh",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_fem_mesh_2_mesh(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
