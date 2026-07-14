from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_mesh_transfinite_volume",
    "freecad_name": "FEM_MeshTransfiniteVolume",
    "label": "Structured Transfinite Volume",
    "kind": "command",
    "command": "FEM_MeshTransfiniteVolume",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_mesh_transfinite_volume(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
