from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_rotate",
    "freecad_name": "Draft_Rotate",
    "label": "Rotate",
    "kind": "command",
    "command": "Draft_Rotate",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def draft_rotate(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
