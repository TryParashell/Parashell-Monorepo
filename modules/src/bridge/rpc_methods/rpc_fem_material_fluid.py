from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_material_fluid",
    "freecad_name": "FEM_MaterialFluid",
    "label": "Fluid Material",
    "kind": "command",
    "command": "FEM_MaterialFluid",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_material_fluid(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
