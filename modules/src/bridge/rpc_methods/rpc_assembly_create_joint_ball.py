from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "assembly_create_joint_ball",
    "freecad_name": "Assembly_CreateJointBall",
    "label": "Ball Joint",
    "kind": "command",
    "command": "Assembly_CreateJointBall",
    "index": 0,
    "workbench_id": "AssemblyWorkbench",
    "conditions": (),
}


@rpc_method
def assembly_create_joint_ball(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
