from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_dressup_tag",
    "freecad_name": "CAM_DressupTag",
    "label": "Tag",
    "kind": "command",
    "command": "CAM_DressupTag",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": (),
}


@rpc_method
def cam_dressup_tag(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
