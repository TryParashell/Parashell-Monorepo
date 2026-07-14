from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_simulator",
    "freecad_name": "CAM_Simulator",
    "label": "Legacy CAM Simulator",
    "kind": "command",
    "command": "CAM_Simulator",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": (),
}


@rpc_method
def cam_simulator(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
