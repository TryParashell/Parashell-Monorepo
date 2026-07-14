from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "robot_simulate",
    "freecad_name": "Robot_Simulate",
    "label": "Simulate Trajectory",
    "kind": "command",
    "command": "Robot_Simulate",
    "index": 0,
    "workbench_id": "RobotWorkbench",
    "conditions": (),
}


@rpc_method
def robot_simulate(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
