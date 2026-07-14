from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_comp_solvers",
    "freecad_name": "FEM_CompSolvers",
    "label": "Solvers",
    "kind": "command",
    "command": "FEM_CompSolvers",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_comp_solvers(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
