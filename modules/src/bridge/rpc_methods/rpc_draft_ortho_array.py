from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_ortho_array",
    "freecad_name": "Draft_OrthoArray",
    "label": "Array",
    "kind": "command",
    "command": "Draft_OrthoArray",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def draft_ortho_array(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
