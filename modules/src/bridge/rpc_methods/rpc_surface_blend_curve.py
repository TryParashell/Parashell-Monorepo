from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "surface_blend_curve",
    "freecad_name": "Surface_BlendCurve",
    "label": "Blend Curve",
    "kind": "command",
    "command": "Surface_BlendCurve",
    "index": 0,
    "workbench_id": "SurfaceWorkbench",
    "conditions": (),
}


@rpc_method
def surface_blend_curve(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
