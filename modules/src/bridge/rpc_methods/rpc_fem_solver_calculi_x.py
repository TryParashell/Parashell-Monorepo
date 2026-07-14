from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_solver_calculi_x",
    "freecad_name": "FEM_SolverCalculiX",
    "label": "Solver CalculiX",
    "kind": "command",
    "command": "FEM_SolverCalculiX",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_solver_calculi_x(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
