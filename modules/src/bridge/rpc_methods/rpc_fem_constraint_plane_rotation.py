from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_constraint_plane_rotation",
    "freecad_name": "FEM_ConstraintPlaneRotation",
    "label": "Plane Multi-Point Constraint",
    "kind": "command",
    "command": "FEM_ConstraintPlaneRotation",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_constraint_plane_rotation(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
