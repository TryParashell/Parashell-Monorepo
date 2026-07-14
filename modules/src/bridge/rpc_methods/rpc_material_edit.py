from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "material_edit",
    "freecad_name": "Material_Edit",
    "label": "Edit",
    "kind": "command",
    "command": "Material_Edit",
    "index": 0,
    "workbench_id": "MaterialWorkbench",
    "conditions": (),
}


@rpc_method
def material_edit(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
