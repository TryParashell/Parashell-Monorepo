from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_snap_ortho",
    "freecad_name": "Draft_Snap_Ortho",
    "label": "Snap Ortho",
    "kind": "command",
    "command": "Draft_Snap_Ortho",
    "index": 0,
    "workbench_id": "BIMWorkbench",
    "conditions": (),
}


@rpc_method
def draft_snap_ortho(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
