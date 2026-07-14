from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_post",
    "freecad_name": "CAM_Post",
    "label": "Post Process",
    "kind": "command",
    "command": "CAM_Post",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": (),
}


@rpc_method
def cam_post(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
