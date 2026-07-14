from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_equation_magnetodynamic_2d",
    "freecad_name": "FEM_EquationMagnetodynamic2D",
    "label": "Magnetodynamic 2D Equation",
    "kind": "command",
    "command": "FEM_EquationMagnetodynamic2D",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_equation_magnetodynamic_2d(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
