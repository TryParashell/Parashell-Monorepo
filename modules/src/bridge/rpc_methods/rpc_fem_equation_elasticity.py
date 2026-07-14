from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_equation_elasticity",
    "freecad_name": "FEM_EquationElasticity",
    "label": "Elasticity Equation",
    "kind": "command",
    "command": "FEM_EquationElasticity",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_equation_elasticity(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
