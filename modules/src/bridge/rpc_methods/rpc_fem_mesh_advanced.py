from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_mesh_advanced",
    "freecad_name": "FEM_MeshAdvanced",
    "label": "Advanced Refinement Types",
    "kind": "command",
    "command": "FEM_MeshAdvanced",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_mesh_advanced(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
