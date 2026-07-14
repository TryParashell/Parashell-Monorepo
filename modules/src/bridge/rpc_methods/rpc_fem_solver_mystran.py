from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_solver_mystran",
    "freecad_name": "FEM_SolverMystran",
    "label": "Solver Mystran",
    "kind": "command",
    "command": "FEM_SolverMystran",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_solver_mystran(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
