from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_ifc_quantities",
    "freecad_name": "BIM_IfcQuantities",
    "label": "Manage IFC Quantities",
    "kind": "command",
    "command": "BIM_IfcQuantities",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_ifc_quantities(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
