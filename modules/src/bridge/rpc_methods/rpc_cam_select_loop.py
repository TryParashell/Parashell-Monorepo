from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_select_loop",
    "freecad_name": "CAM_SelectLoop",
    "label": "Finish Selecting Loop",
    "kind": "command",
    "command": "CAM_SelectLoop",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": (),
}


@rpc_method
def cam_select_loop(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
