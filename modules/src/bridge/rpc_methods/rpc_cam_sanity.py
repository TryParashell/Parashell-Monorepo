from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_sanity",
    "freecad_name": "CAM_Sanity",
    "label": "Sanity Check",
    "kind": "command",
    "command": "CAM_Sanity",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": (),
}


@rpc_method
def cam_sanity(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
