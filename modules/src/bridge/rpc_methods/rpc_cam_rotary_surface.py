from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_rotary_surface",
    "freecad_name": "CAM_RotarySurface",
    "label": "Rotary Surface",
    "kind": "command",
    "command": "CAM_RotarySurface",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": ("experimental features also enabled",),
}


@rpc_method
def cam_rotary_surface(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
