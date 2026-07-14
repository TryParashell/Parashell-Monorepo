from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "draft_working_plane_proxy",
    "freecad_name": "Draft_WorkingPlaneProxy",
    "label": "Working Plane Proxy",
    "kind": "command",
    "command": "Draft_WorkingPlaneProxy",
    "index": 0,
    "workbench_id": "DraftWorkbench",
    "conditions": (),
}


@rpc_method
def draft_working_plane_proxy(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
