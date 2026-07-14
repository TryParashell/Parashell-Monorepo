from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_constraint_fixed",
    "freecad_name": "FEM_ConstraintFixed",
    "label": "Fixed Boundary Condition",
    "kind": "command",
    "command": "FEM_ConstraintFixed",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_constraint_fixed(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
