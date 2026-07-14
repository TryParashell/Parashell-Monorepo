from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_comp_mech_equations",
    "freecad_name": "FEM_CompMechEquations",
    "label": "Mechanical Equations",
    "kind": "command",
    "command": "FEM_CompMechEquations",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_comp_mech_equations(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
