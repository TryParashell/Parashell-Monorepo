from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_constraint_transform",
    "freecad_name": "FEM_ConstraintTransform",
    "label": "Local Coordinate System",
    "kind": "command",
    "command": "FEM_ConstraintTransform",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_constraint_transform(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
