from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_solver_control",
    "freecad_name": "FEM_SolverControl",
    "label": "Solver Job Control",
    "kind": "command",
    "command": "FEM_SolverControl",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_solver_control(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
