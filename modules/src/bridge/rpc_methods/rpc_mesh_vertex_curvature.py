from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_vertex_curvature",
    "freecad_name": "Mesh_VertexCurvature",
    "label": "Curvature Plot",
    "kind": "command",
    "command": "Mesh_VertexCurvature",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_vertex_curvature(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
