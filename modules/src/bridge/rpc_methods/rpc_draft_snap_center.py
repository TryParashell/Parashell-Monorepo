from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_snap_center",
    "freecad_name": "Draft_Snap_Center",
    "label": "Snap Center",
    "kind": "command",
    "command": "Draft_Snap_Center",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def draft_snap_center(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
