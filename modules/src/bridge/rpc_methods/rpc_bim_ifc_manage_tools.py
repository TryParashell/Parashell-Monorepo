from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "bim_ifc_manage_tools",
    "freecad_name": "BIM_IfcManageTools",
    "label": "IFC Management",
    "kind": "command",
    "command": "BIM_IfcManageTools",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def bim_ifc_manage_tools(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
