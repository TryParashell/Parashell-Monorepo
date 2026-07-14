from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_equation_electricforce",
    "freecad_name": "FEM_EquationElectricforce",
    "label": "Electricforce Equation",
    "kind": "command",
    "command": "FEM_EquationElectricforce",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_equation_electricforce(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
