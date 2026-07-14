from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_mesh_netgen_from_shape",
    "freecad_name": "FEM_MeshNetgenFromShape",
    "label": "Mesh From Shape by Netgen",
    "kind": "command",
    "command": "FEM_MeshNetgenFromShape",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_mesh_netgen_from_shape(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
