from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "robot_trajectory_compound",
    "freecad_name": "Robot_TrajectoryCompound",
    "label": "Trajectory Compound",
    "kind": "command",
    "command": "Robot_TrajectoryCompound",
    "index": 0,
    "workbench_id": "RobotWorkbench",
    "conditions": (),
}


@rpc_method
def robot_trajectory_compound(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
