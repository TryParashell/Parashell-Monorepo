from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "robot_insert_waypoint_preselect",
    "freecad_name": "Robot_InsertWaypointPreselect",
    "label": "Insert in Trajectory",
    "kind": "command",
    "command": "Robot_InsertWaypointPreselect",
    "index": 0,
    "workbench_id": "RobotWorkbench",
    "conditions": (),
}


@rpc_method
def robot_insert_waypoint_preselect(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
