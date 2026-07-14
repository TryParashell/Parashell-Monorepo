from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_evaluate_solid",
    "freecad_name": "Mesh_EvaluateSolid",
    "label": "Evaluate Solid",
    "kind": "command",
    "command": "Mesh_EvaluateSolid",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_evaluate_solid(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
