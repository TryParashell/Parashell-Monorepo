from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_ifc_properties",
    "freecad_name": "BIM_IfcProperties",
    "label": "Manage IFC Properties",
    "kind": "command",
    "command": "BIM_IfcProperties",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_ifc_properties(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
