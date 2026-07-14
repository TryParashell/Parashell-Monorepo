from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_comp_em_equations",
    "freecad_name": "FEM_CompEmEquations",
    "label": "Electromagnetic Equations",
    "kind": "command",
    "command": "FEM_CompEmEquations",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_comp_em_equations(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
