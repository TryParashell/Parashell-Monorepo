from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "surface_curve_on_mesh",
    "freecad_name": "Surface_CurveOnMesh",
    "label": "Curve on Mesh",
    "kind": "command",
    "command": "Surface_CurveOnMesh",
    "index": 0,
    "workbench_id": "SurfaceWorkbench",
    "conditions": (),
}


@rpc_method
def surface_curve_on_mesh(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
