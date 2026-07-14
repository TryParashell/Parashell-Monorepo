from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_constraint_heatflux",
    "freecad_name": "FEM_ConstraintHeatflux",
    "label": "Heat Flux Load",
    "kind": "command",
    "command": "FEM_ConstraintHeatflux",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_constraint_heatflux(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
