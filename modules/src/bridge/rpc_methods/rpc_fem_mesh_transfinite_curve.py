from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_mesh_transfinite_curve",
    "freecad_name": "FEM_MeshTransfiniteCurve",
    "label": "Structured Transfinite Curve",
    "kind": "command",
    "command": "FEM_MeshTransfiniteCurve",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_mesh_transfinite_curve(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
