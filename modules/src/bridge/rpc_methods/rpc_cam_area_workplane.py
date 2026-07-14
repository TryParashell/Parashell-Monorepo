from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_area_workplane",
    "freecad_name": "CAM_Area_Workplane",
    "label": "Area Workplane",
    "kind": "command",
    "command": "CAM_Area_Workplane",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": ("experimental features enabled",),
}


@rpc_method
def cam_area_workplane(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
