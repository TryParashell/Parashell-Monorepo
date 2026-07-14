from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_fillet",
    "freecad_name": "Draft_Fillet",
    "label": "Fillet",
    "kind": "command",
    "command": "Draft_Fillet",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def draft_fillet(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
