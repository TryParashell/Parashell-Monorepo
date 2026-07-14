from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "surface_extend_face",
    "freecad_name": "Surface_ExtendFace",
    "label": "Extend Face",
    "kind": "command",
    "command": "Surface_ExtendFace",
    "index": 0,
    "workbench_id": "SurfaceWorkbench",
    "conditions": (),
}


@rpc_method
def surface_extend_face(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
