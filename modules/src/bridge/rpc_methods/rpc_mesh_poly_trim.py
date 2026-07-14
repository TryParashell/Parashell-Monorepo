from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_poly_trim",
    "freecad_name": "Mesh_PolyTrim",
    "label": "Trim",
    "kind": "command",
    "command": "Mesh_PolyTrim",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_poly_trim(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
