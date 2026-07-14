from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_dressup_dogbone",
    "freecad_name": "CAM_DressupDogbone",
    "label": "Dogbone",
    "kind": "command",
    "command": "CAM_DressupDogbone",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": (),
}


@rpc_method
def cam_dressup_dogbone(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
