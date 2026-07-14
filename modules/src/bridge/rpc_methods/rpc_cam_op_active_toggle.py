from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_op_active_toggle",
    "freecad_name": "CAM_OpActiveToggle",
    "label": "Toggle Operation",
    "kind": "command",
    "command": "CAM_OpActiveToggle",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": (),
}


@rpc_method
def cam_op_active_toggle(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
