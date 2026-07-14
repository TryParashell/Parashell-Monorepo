from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_element_rotation_1d",
    "freecad_name": "FEM_ElementRotation1D",
    "label": "Beam Rotation",
    "kind": "command",
    "command": "FEM_ElementRotation1D",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_element_rotation_1d(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
