from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_ifc_elements",
    "freecad_name": "BIM_IfcElements",
    "label": "Manage IFC Elements",
    "kind": "command",
    "command": "BIM_IfcElements",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_ifc_elements(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
