from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "fem_constraint_electric_charge_density",
    "freecad_name": "FEM_ConstraintElectricChargeDensity",
    "label": "Electric Charge Density",
    "kind": "command",
    "command": "FEM_ConstraintElectricChargeDensity",
    "index": 0,
    "workbench_id": "FemWorkbench",
    "conditions": (),
}


@rpc_method
def fem_constraint_electric_charge_density(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
