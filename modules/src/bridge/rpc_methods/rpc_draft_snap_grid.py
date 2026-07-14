from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_snap_grid",
    "freecad_name": "Draft_Snap_Grid",
    "label": "Snap Grid",
    "kind": "command",
    "command": "Draft_Snap_Grid",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def draft_snap_grid(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
