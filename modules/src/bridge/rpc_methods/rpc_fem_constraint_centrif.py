from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_constraint_centrif",
    "freecad_name": "FEM_ConstraintCentrif",
    "label": "Centrifugal Load",
    "kind": "command",
    "command": "FEM_ConstraintCentrif",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_constraint_centrif(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
