from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "robot_set_home_pos",
    "freecad_name": "Robot_SetHomePos",
    "label": "Set Home Position",
    "kind": "command",
    "command": "Robot_SetHomePos",
    "index": 0,
    "workbench_id": "RobotWorkbench",
    "conditions": (),
}


@rpc_method
def robot_set_home_pos(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
