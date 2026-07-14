from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "ifc_save",
    "freecad_name": "IFC_Save",
    "label": "Save IFC File",
    "kind": "command",
    "command": "IFC_Save",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": ("active BIM document is locked to a native IFC file",),
}


@rpc_method
def ifc_save(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
