from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_element_fluid_1d",
    "freecad_name": "FEM_ElementFluid1D",
    "label": "Fluid Section for 1D Flow",
    "kind": "command",
    "command": "FEM_ElementFluid1D",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_element_fluid_1d(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
