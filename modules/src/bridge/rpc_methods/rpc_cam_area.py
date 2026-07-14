from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_area",
    "freecad_name": "CAM_Area",
    "label": "Area",
    "kind": "command",
    "command": "CAM_Area",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": ("experimental features enabled",),
}


@rpc_method
def cam_area(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
