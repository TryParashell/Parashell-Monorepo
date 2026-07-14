from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "robot_edge_2_trac",
    "freecad_name": "Robot_Edge2Trac",
    "label": "Edge to Trajectory",
    "kind": "command",
    "command": "Robot_Edge2Trac",
    "index": 0,
    "workbench_id": "RobotWorkbench",
    "conditions": (),
}


@rpc_method
def robot_edge_2_trac(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
