from __future__ import annotations

from rpc import Any, rpc_method
from toolbar_rpc import run_toolbar_rpc

OPERATION: dict[str, Any] = {
    "tool_name": "cam_engrave",
    "freecad_name": "CAM_Engrave",
    "label": "Engrave",
    "kind": "command",
    "command": "CAM_Engrave",
    "index": 0,
    "workbench_id": "CAMWorkbench",
    "conditions": (),
}


@rpc_method
def cam_engrave(self) -> dict[str, Any]:
    return run_toolbar_rpc(self, OPERATION)
