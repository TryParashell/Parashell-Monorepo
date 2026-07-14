from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_slot",
    "freecad_name": "CAM_Slot",
    "label": "Slot",
    "kind": "command",
    "command": "CAM_Slot",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": ("experimental features enabled; duplicate source insertion",),
}


@rpc_method
def cam_slot(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
