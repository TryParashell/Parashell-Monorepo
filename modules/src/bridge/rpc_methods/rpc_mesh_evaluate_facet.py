from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_evaluate_facet",
    "freecad_name": "Mesh_EvaluateFacet",
    "label": "Face Info",
    "kind": "command",
    "command": "Mesh_EvaluateFacet",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_evaluate_facet(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
