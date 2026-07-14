from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "robot_create_trajectory",
    "freecad_name": "Robot_CreateTrajectory",
    "label": "Trajectory",
    "kind": "command",
    "command": "Robot_CreateTrajectory",
    "index": 0,
    "workbench_id": "RobotWorkbench",
    "conditions": (),
}


@rpc_method
def robot_create_trajectory(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
