from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_simulator_gl",
    "freecad_name": "CAM_SimulatorGL",
    "label": "CAM Simulator",
    "kind": "command",
    "command": "CAM_SimulatorGL",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": (),
}


@rpc_method
def cam_simulator_gl(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
