from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_constraint_initial_temperature",
    "freecad_name": "FEM_ConstraintInitialTemperature",
    "label": "Initial Temperature",
    "kind": "command",
    "command": "FEM_ConstraintInitialTemperature",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_constraint_initial_temperature(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
