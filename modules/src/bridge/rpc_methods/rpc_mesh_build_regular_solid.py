from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_build_regular_solid",
    "freecad_name": "Mesh_BuildRegularSolid",
    "label": "Regular Solid",
    "kind": "command",
    "command": "Mesh_BuildRegularSolid",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_build_regular_solid(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
