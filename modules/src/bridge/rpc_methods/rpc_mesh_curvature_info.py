from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_curvature_info",
    "freecad_name": "Mesh_CurvatureInfo",
    "label": "Curvature Info",
    "kind": "command",
    "command": "Mesh_CurvatureInfo",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_curvature_info(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
