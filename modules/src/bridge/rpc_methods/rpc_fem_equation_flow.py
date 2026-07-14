from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_equation_flow",
    "freecad_name": "FEM_EquationFlow",
    "label": "Flow Equation",
    "kind": "command",
    "command": "FEM_EquationFlow",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_equation_flow(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
