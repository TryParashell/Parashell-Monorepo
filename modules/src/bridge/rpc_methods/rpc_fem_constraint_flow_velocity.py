from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_constraint_flow_velocity",
    "freecad_name": "FEM_ConstraintFlowVelocity",
    "label": "Flow Velocity Boundary Condition",
    "kind": "command",
    "command": "FEM_ConstraintFlowVelocity",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_constraint_flow_velocity(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
