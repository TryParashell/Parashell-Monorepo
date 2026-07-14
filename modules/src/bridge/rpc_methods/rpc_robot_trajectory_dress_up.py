from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "robot_trajectory_dress_up",
    "freecad_name": "Robot_TrajectoryDressUp",
    "label": "Dress-Up Trajectory",
    "kind": "command",
    "command": "Robot_TrajectoryDressUp",
    "index": 0,
    "workbench_id": "RobotWorkbench",
    "conditions": (),
}


@rpc_method
def robot_trajectory_dress_up(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
