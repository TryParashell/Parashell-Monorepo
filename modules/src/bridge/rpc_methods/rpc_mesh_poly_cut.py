from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "mesh_poly_cut",
    "freecad_name": "Mesh_PolyCut",
    "label": "Cut",
    "kind": "command",
    "command": "Mesh_PolyCut",
    "index": 0,
    "workbench_id": "MeshWorkbench",
    "conditions": (),
}


@rpc_method
def mesh_poly_cut(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
