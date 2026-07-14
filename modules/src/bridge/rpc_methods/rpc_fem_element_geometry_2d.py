from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_element_geometry_2d",
    "freecad_name": "FEM_ElementGeometry2D",
    "label": "Shell Plate Thickness",
    "kind": "command",
    "command": "FEM_ElementGeometry2D",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_element_geometry_2d(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
