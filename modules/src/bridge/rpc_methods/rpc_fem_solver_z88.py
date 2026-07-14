from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_solver_z88",
    "freecad_name": "FEM_SolverZ88",
    "label": "Solver Z88",
    "kind": "command",
    "command": "FEM_SolverZ88",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_solver_z88(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
