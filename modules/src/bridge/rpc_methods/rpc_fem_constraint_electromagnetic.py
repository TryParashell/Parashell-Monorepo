from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_constraint_electromagnetic",
    "freecad_name": "FEM_ConstraintElectromagnetic",
    "label": "Electromagnetic Boundary Condition",
    "kind": "command",
    "command": "FEM_ConstraintElectromagnetic",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_constraint_electromagnetic(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
