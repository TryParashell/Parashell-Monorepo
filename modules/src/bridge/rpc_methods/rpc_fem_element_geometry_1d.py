from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_element_geometry_1d",
    "freecad_name": "FEM_ElementGeometry1D",
    "label": "Beam Cross Section",
    "kind": "command",
    "command": "FEM_ElementGeometry1D",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_element_geometry_1d(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
