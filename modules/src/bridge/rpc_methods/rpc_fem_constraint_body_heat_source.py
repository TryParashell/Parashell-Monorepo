from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_constraint_body_heat_source",
    "freecad_name": "FEM_ConstraintBodyHeatSource",
    "label": "Body Heat Source",
    "kind": "command",
    "command": "FEM_ConstraintBodyHeatSource",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_constraint_body_heat_source(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
